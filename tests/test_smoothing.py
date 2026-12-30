"""Causality, exact-time weighting and threshold semantics for offline research (MIT)."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'host'))
from openfault.smoothing import DbSmoother,spread,analyze_rows,crosscheck_thresholds


class SmoothingTests(unittest.TestCase):
    def feature(self,seq,state='normal',seen=4,settling=False):
        return {'v':2,'source':'microphone','seq':seq,'uptime_ms':round(seq*1024/15957*1000),
                'state':state,'rms_dbfs_centi':-6000,'rms_ppb':1000000,'dominant_hz':100,
                'score_milli':0,'clipped':0,'sample_rate_hz':15957,'overruns':0,
                'cal_seen':seen,'cal_target':4,'cal_accepted':4 if state=='normal' else 0,
                'cal_rejected':0,'settling':settling,'bands_dbfs_centi':[-7000]*12}

    def test_no_output_until_full_history_and_no_future_samples(self):
        s=DbSmoother()
        for i in range(15):self.assertIsNone(s.push(-60,15957))
        self.assertAlmostEqual(s.push(-60,15957),-60)
        self.assertAlmostEqual(s.push(-50,15957),-60+10*1024/15957)

    def test_partial_oldest_window_is_weighted_exactly(self):
        s=DbSmoother()
        for i in range(15):s.push(-60,16000)
        self.assertAlmostEqual(s.push(-50,16000),-59.36)
        self.assertAlmostEqual(s.duration,1)

    def test_threshold_floor_and_reported_258_db_example(self):
        self.assertEqual(spread([-60]*30)['entry_offset_db'],3)
        self.assertAlmostEqual(6*max(2.58,.5),15.48)
        stats=spread([-60]*8+[-30]*3,True)
        self.assertEqual(stats['rejected'],3)

    def test_last_settling_window_is_not_a_calibration_sample(self):
        rows=[self.feature(i,'calibrating',0,i<31) for i in range(32)]
        rows.extend(self.feature(31+i,'calibrating',i) for i in range(1,5))
        rows.append({'type':'calibration_summary','v':2,'seen':4,'accepted':4,
                     'rejected_clipped':0,'rejected_outlier':0,'clipped_samples':0,
                     'mean_dbfs_centi':-6000,'std_db_centi':0,'valid':True,
                     'reason':'none','min_signal_dbfs_centi':-12000})
        result=analyze_rows(rows)['calibrations'][0]
        self.assertTrue(result['complete_collection'])
        self.assertEqual(result['observed_collection_windows'],4)
        self.assertEqual(result['smoothed_reconstructed']['input_count'],4)

    def test_gap_requires_new_full_smoothing_history(self):
        rows=[self.feature(i if i<30 else i+1) for i in range(50)]
        result=analyze_rows(rows)
        self.assertEqual(result['sequence_gap_boundaries'],1)
        self.assertEqual(result['post_calibration_all_states_smoothed']['count'],20)

    def test_crosscheck_keeps_calibration_center_and_counts_outside_time(self):
        rows=[{'event':self.feature(i),'host_elapsed_s':i*1024/15957,'phase':'stable'} for i in range(1000)]
        references=[{'source':'fixed_calibration','calibration':{'complete_collection':True,
                     'reported':{'valid':True,'mean_dbfs_centi':-5000},'phase':'quiet',
                     'smoothed_reconstructed':{'mean_dbfs':-50,'std_db':.5,'entry_offset_db':3}}}]
        result=crosscheck_thresholds(rows,references,'stable')
        self.assertAlmostEqual(result['bands'][0]['outside_time_fraction'],1)
        self.assertEqual(result['bands'][0]['entry_low_dbfs'],-53)
        self.assertEqual(result['eligible_smoothed_windows'],985)
        self.assertEqual(len(result['full_minute_means']),1)
        self.assertAlmostEqual(result['minute_smoothed_mean_range_dbfs'][0],-60)


if __name__=='__main__':unittest.main()

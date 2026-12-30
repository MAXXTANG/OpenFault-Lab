"""Offline causal dB smoothing research; no firmware parameters are changed (MIT)."""
from collections import deque
import math
import statistics
from .events import validate, unwrap


class DbSmoother:
    """Time-weighted arithmetic dB mean over exactly the preceding one second.

    Each recorded window represents 1024/sample_rate seconds. This uses the
    declared I2S clock, not host arrival timing or a measured sample clock.
    """
    def __init__(self, seconds=1.0):
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("Smoothing duration must be positive")
        self.seconds=seconds;self.values=deque();self.duration=0.;self.weighted=0.

    def push(self, db, sample_rate):
        duration=1024/sample_rate
        self.values.append([db,duration]);self.duration+=duration;self.weighted+=db*duration
        excess=self.duration-self.seconds
        while excess>1e-12:
            value,span=self.values[0];removed=min(span,excess)
            self.duration-=removed;self.weighted-=value*removed;excess-=removed
            if removed>=span-1e-12:self.values.popleft()
            else:self.values[0][1]-=removed
        return self.weighted/self.duration if self.duration>=self.seconds-1e-9 else None


def spread(values, robust=False):
    values=list(values)
    if len(values)<2:return {"count":len(values),"std_db":None,"entry_offset_db":None}
    seen=len(values);limit=None
    if robust:
        center=statistics.median(values)
        mad=statistics.median(abs(v-center) for v in values)
        limit=max(1.5,3*1.4826*mad)
        values=[v for v in values if abs(v-center)<=limit]
    deviation=statistics.stdev(values) if len(values)>=2 else None
    offset=6*max(deviation,.5) if deviation is not None else None
    mean=statistics.mean(values) if values else None
    return {"input_count":seen,"count":len(values),"rejected":seen-len(values),
            "mean_dbfs":mean,"std_db":deviation,"entry_offset_db":offset,
            "entry_low_dbfs":mean-offset if offset is not None else None,
            "entry_high_dbfs":mean+offset if offset is not None else None,
            "robust_limit_db":limit}


def analyze_rows(rows, phase=None):
    smoother=DbSmoother();previous=None;rate=None
    raw_cal=[];smooth_cal=[];cal_seen=0;post_raw=[];post_smooth=[]
    calibrations=[];excluded=0;gaps=0;segment_phase=None;cal_terminal=False
    for row in rows:
        # The private operator journal adds phase/connection metadata. Normalize
        # that wrapper locally; retain the public event schema unchanged.
        event=row['event'] if 'event' in row else unwrap(row);tag=row.get("phase")
        if phase is not None and tag!=phase:
            smoother=DbSmoother();previous=None;continue
        kind=validate(event,event.get("source",event.get("mode","microphone")),allow_raw=True)
        if kind in ("boot","calibration_reset"):
            smoother=DbSmoother();previous=None;raw_cal=[];smooth_cal=[];cal_seen=0;segment_phase=tag;cal_terminal=False
        if kind=="calibration_summary":
            calibrations.append({"phase":segment_phase or tag,"reported":event,
                "complete_collection":cal_seen==event["seen"],"observed_collection_windows":cal_seen,
                "raw_reconstructed":spread(raw_cal,True),"smoothed_reconstructed":spread(smooth_cal,True),
                "reported_entry_offset_db":6*max(event["std_db_centi"]/100,.5) if event["valid"] else None})
            raw_cal=[];smooth_cal=[];cal_seen=0;cal_terminal=True
        if kind!="features" or event.get("v")!=2:continue
        if event["source"]!="microphone":raise ValueError("Use actual microphone v2 features for this analysis")
        reset=previous is not None and (event["seq"]-previous)%2**32!=1
        if reset:gaps+=1
        if reset or rate!=event["sample_rate_hz"]:smoother=DbSmoother()
        previous=event["seq"];rate=event["sample_rate_hz"]
        # Telemetry is formatted after update: the final settling window already
        # reports settling=false but cal_seen is still zero. Do not count it.
        collecting=not cal_terminal and event['state']=='calibrating' and not event['settling'] and event['cal_seen']>0
        if collecting:cal_seen+=1
        if event["overruns"] or event["clipped"]:
            excluded+=1;smoother=DbSmoother();continue
        value=event["rms_dbfs_centi"]/100;smoothed=smoother.push(value,rate)
        if collecting:
            raw_cal.append(value)
            if smoothed is not None:smooth_cal.append(smoothed)
        elif event["state"]!="calibrating":
            post_raw.append(value)
            if smoothed is not None:post_smooth.append(smoothed)
    return {"calibrations":calibrations,"post_calibration_all_states_raw":spread(post_raw),
            "post_calibration_all_states_smoothed":spread(post_smooth),"excluded_clipped_or_overrun_windows":excluded,
            "sequence_gap_boundaries":gaps,"phase_filter":phase,
            "method":"Causal exact 1.000 s time-weighted arithmetic mean of dBFS; 1024/declared I2S rate per window; settling primes each calibration; no smoothing across reset, gap, clock change or clipped/overrun window",
            "threshold_rule":"Research only: +/-6*max(sample std,0.5 dB); calibration replays use original median/MAD rule separately on raw and smoothed values",
            "limitations":["Centi-dB reconstruction differs from original MCU floats; rejection near boundaries can differ",
                "Overlapping smoothed values are correlated; no independent-sample confidence or accuracy claim",
                "Post-calibration spread includes all predicted states and may include unlabeled drift/actions",
                "Smoothing changes response time and outlier rejection; no firmware change or labeled sensitivity validation"]}


def crosscheck_thresholds(rows, references, phase=None):
    """Freeze short-calibration bands, then measure long-record outside-band time.

    No calibration is fitted on evaluation data. Occupancy is pointwise, without
    firmware persistence/hysteresis; it is not a labelled false-positive rate.
    """
    smoother=DbSmoother();previous=None;rate=None;first_time=None;last_time=None
    values=[];weights=[];minutes={};gap_boundaries=0
    for row in rows:
        if phase is not None and row.get('phase')!=phase:
            smoother=DbSmoother();previous=None;continue
        event=row['event'] if 'event' in row else unwrap(row)
        kind=validate(event,event.get('source',event.get('mode','microphone')),allow_raw=True)
        if kind in ('boot','calibration_reset'):
            smoother=DbSmoother();previous=None
        if kind!='features' or event.get('v')!=2:continue
        if event['source']!='microphone':raise ValueError('Comparison requires microphone v2 features')
        at=row.get('host_elapsed_s')
        if at is None and 'host_elapsed_ms' in row:at=row['host_elapsed_ms']/1000
        if type(at) not in (int,float) or not math.isfinite(at):
            raise ValueError('Comparison requires finite recorded host times')
        if last_time is not None and at<last_time:raise ValueError('Comparison host time moved backwards')
        if first_time is None:first_time=at
        last_time=at
        if previous is not None and (event['seq']-previous)%2**32!=1:
            smoother=DbSmoother();gap_boundaries+=1
        if rate!=event['sample_rate_hz']:smoother=DbSmoother()
        previous=event['seq'];rate=event['sample_rate_hz']
        if event['overruns'] or event['clipped']:
            smoother=DbSmoother();continue
        raw=event['rms_dbfs_centi']/100;smoothed=smoother.push(raw,rate)
        bucket=minutes.setdefault(int((at-first_time)//60),{'raw':[],'smoothed':[]})
        bucket['raw'].append(raw)
        if smoothed is not None:
            values.append(smoothed);weights.append(1024/rate);bucket['smoothed'].append(smoothed)
    if not values:raise ValueError('No full smoothing history in comparison interval')
    eligible_seconds=math.fsum(weights);bands=[];reported_means=[]
    for reference in references:
        cal=reference['calibration'];fit=cal['smoothed_reconstructed']
        if not cal['complete_collection'] or cal['reported']['valid'] is not True or fit['std_db'] is None:
            continue
        center=fit['mean_dbfs'];offset=fit['entry_offset_db']
        outside=[i for i,value in enumerate(values) if abs(value-center)>offset]
        seconds=math.fsum(weights[i] for i in outside)
        reported_mean=cal['reported']['mean_dbfs_centi']/100;reported_means.append(reported_mean)
        bands.append({'source':reference['source'],'phase':cal['phase'],'calibration_reported_mean_dbfs':reported_mean,
                      'smoothed_calibration_mean_dbfs':center,'entry_offset_db':offset,
                      'entry_low_dbfs':center-offset,'entry_high_dbfs':center+offset,
                      'outside_windows':len(outside),'outside_seconds':seconds,
                      'outside_time_fraction':seconds/eligible_seconds,
                      'outside_time_percent':100*seconds/eligible_seconds})
    full_minutes=int((last_time-first_time)//60)
    minute_means=[{'minute':m,'raw_mean_dbfs':statistics.mean(minutes[m]['raw']),
                   'smoothed_mean_dbfs':statistics.mean(minutes[m]['smoothed']),
                   'raw_windows':len(minutes[m]['raw']),'smoothed_windows':len(minutes[m]['smoothed'])}
                  for m in range(full_minutes) if m in minutes and minutes[m]['smoothed']]
    return {'comparison_phase':phase,'eligible_smoothed_windows':len(values),'eligible_window_seconds':eligible_seconds,
            'host_span_seconds':last_time-first_time,'sequence_gap_boundaries':gap_boundaries,'bands':bands,
            'full_minute_means':minute_means,
            'minute_smoothed_mean_range_dbfs':[min(m['smoothed_mean_dbfs'] for m in minute_means),
                                             max(m['smoothed_mean_dbfs'] for m in minute_means)] if minute_means else None,
            'calibration_reported_mean_range_dbfs':[min(reported_means),max(reported_means)] if reported_means else None,
            'method':'Freeze each separately refitted smoothed calibration mean +/-6*max(std,0.5); sum outside-band output-window time / eligible output-window time; omit initial warmup; minute means use full host-minute bins and exclude the final partial minute',
            'limitation':'Pointwise occupancy only; no entry/recovery persistence, scene labels, diagnosis or false-positive-rate claim; fan state is unconfirmed'}

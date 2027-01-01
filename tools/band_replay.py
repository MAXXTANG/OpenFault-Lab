"""Independent host reference for manual and auto-start band fits (MIT)."""
from statistics import median, stdev
from train_tiny_audio import score


def advance_alarm(alarm, streak, value):
    evidence = value <= 1.5 if alarm else value >= 3.
    streak = streak + 1 if evidence else 0
    if streak == (8 if alarm else 3):
        return not alarm, 0
    return alarm, streak


def v2_fit(adjusted, collection):
    """Independent reference in centi-dB, using the original training scales."""
    columns = list(zip(*collection))
    sd = [stdev(c)/100 for c in columns]
    inv = adjusted["inv_std"]
    scales = [a/min(1.5, max(1., s*a)) for s, a in zip(sd, inv)]
    common = all(sd[i]*inv[i] > 2 for i in range(8, 12))
    return dict(adjusted, inv_std=scales), [median(c) for c in columns[8:]] if common else None


def fitted_score(adjusted, row, centers=None):
    if centers:
        shift = median(x-c for x, c in zip(row[8:], centers))
        delta = round(max(-1200, min(1200, shift)) * .8)
        row = row[:8] + [min(0, max(-16000, x-delta)) for x in row[8:]]
    return score(adjusted, [x/100 for x in row])


def reference_diagnostic(adjusted, collection, centers=None, original=None):
    """Would the frozen policy alert on the very vectors it used for centering?"""
    values = [fitted_score(adjusted, row, centers) for row in collection]
    alarm = False
    streak = entries = alert_windows = 0
    for value in values:
        previous = alarm
        alarm, streak = advance_alarm(alarm, streak, value)
        entries += int(alarm and not previous)
        alert_windows += int(alarm)
    return dict(
        windows=len(values), at_or_above_entry=sum(v >= 3. for v in values),
        simulated_entries=entries, simulated_alert_windows=alert_windows,
        check="review" if entries else "no_self_alert",
        local_std_db=[round(stdev(col)/100, 4) for col in zip(*collection)],
        training_scale_db=[round(1/s, 4) for s in (original or adjusted)["inv_std"]],
        scope="In-sample host replay of the fit only. No physical LED observation or accuracy estimate.")


class BandReplay:
    def __init__(self, model, medians):
        if not isinstance(medians, list) or len(medians) != 12 or not all(
                type(v) in (float, int) and -160 <= v <= .01 for v in medians):
            raise ValueError("Expected 12 training medians from --band-reference")
        self.model = model
        self.medians = medians
        self.issues = set()
        self.compared = self.reports = self.rejected = 0
        self.max_error = 0.
        self.auto = False
        self.policy = None
        self.delayed_retry = False
        self.retries = 0
        self.decisions = self.alarms = self.recoveries = self.summaries = 0
        self.max_decision_error = 0.
        self.reference_checks = []
        self.last_phase, self.last_mse = "idle", None
        self.reset(False)

    def reset(self, requested):
        # A reset may be interposed between a feature and its delayed report.
        self.requested = requested and not self.auto
        self.phase = "collecting" if self.auto else "idle"
        self.failure_reason = None
        self.age = self.streak = 0
        self.alarm = self.confirmed = False
        self.collection = []
        self.guard = 0
        self.adjusted = None
        self.centers = None

    def decision(self, event, usable):
        if not self.confirmed:
            self.issues.add("missing_auto_summary")
        if self.phase != "ready":
            if event["state"] != "calibrating" or event["score_milli"]:
                self.issues.add("decision_without_fit")
            return
        value = fitted_score(self.adjusted, event["bands_dbfs_centi"], self.centers) if usable else 3.
        error = abs(event["score_milli"]/1000 - value)
        self.max_decision_error = max(self.max_decision_error, error)
        if error > .00101 + 1e-5 * value:
            self.issues.add("decision_score_mismatch")
        previous = self.alarm
        self.alarm, self.streak = advance_alarm(self.alarm, self.streak, value)
        if self.alarm != previous:
            self.alarms += int(self.alarm)
            self.recoveries += int(not self.alarm)
        if event["state"] != ("anomaly" if self.alarm else "normal"):
            self.issues.add("decision_state_mismatch")
        self.decisions += 1
        if usable:
            self.last_mse = value

    def feature(self, event):
        self.last_mse = None
        usable = not event["clipped"] and event["rms_dbfs_centi"] >= -12000
        if self.auto:
            self.age += 1
            if (event["cal_target"] != 436 or event["cal_seen"] != min(436, max(0, self.age-24))
                    or event["settling"] != (self.age < 24)):
                self.issues.add("auto_calibration_timing")
            if self.age > 460:
                self.decision(event, usable)
                self.last_phase = self.phase
                return
            if event["state"] != "calibrating" or event["score_milli"]:
                self.issues.add("premature_decision")
            if self.age <= 24:
                self.last_phase = self.phase
                return
        if self.phase in ("collecting", "guard") and (not usable or (not self.auto and event["state"] != "normal")):
            self.phase = "rejected"
            self.rejected += 1
        elif self.phase == "collecting":
            self.collection.append(event["bands_dbfs_centi"])
            if len(self.collection) == (420 if self.auto else 468):
                self.phase = "guard"
        elif self.phase == "guard":
            self.guard += 1
            if self.guard == 16:
                center = [median(c)/100 for c in zip(*self.collection)]
                means = [m + x - ref for m, x, ref in zip(self.model["mean"], center, self.medians)]
                self.adjusted = dict(self.model, mean=means)
                if self.policy in ("ae_v2", "ae_v3", "ae_v4"):
                    self.adjusted, self.centers = v2_fit(self.adjusted, self.collection)
                self.phase = "ready"
        elif self.phase == "ready" and usable and event["seq"] % 64 == 31:
            self.last_mse = score(self.adjusted, [v/100 for v in event["bands_dbfs_centi"]])
        self.last_phase = self.phase

    def consume(self, kind, event):
        if kind == "boot":
            self.policy = event.get("decision")
            self.delayed_retry = (self.policy == "ae_v4" or
                               (self.policy == "ae_v3" and event.get("revision") in ("C", "D")))
            self.auto = self.policy in ("ae_v1", "ae_v2", "ae_v3", "ae_v4")
            if self.auto and (event["enter_milli"], event["exit_milli"], event["enter_windows"],
                              event["exit_windows"]) != (3000, 1500, 3, 8):
                self.issues.add("decision_threshold_mismatch")
        if kind in ("boot", "calibration_reset"):
            if event.get("reason") == "auto_retry":
                self.retries += 1
                delayed = (self.retries == 3 and self.delayed_retry and
                           self.failure_reason == "unstable_baseline")
                if (self.policy not in ("ae_v2", "ae_v3", "ae_v4") or self.phase != "rejected" or
                        not self.confirmed or self.age != (3691 if delayed else 492) or
                        (self.retries > 2 and not delayed)):
                    self.issues.add("unexpected_auto_retry")
            else:
                self.retries = 0
            self.reset(kind == "calibration_reset")
        elif kind == "calibration_summary" and self.auto:
            on_time = self.age == 460 and not self.confirmed and event["seen"] == 436
            if not on_time:
                self.issues.add("auto_summary_timing")
            self.confirmed = True
            self.failure_reason = event.get("reason")
            self.summaries += 1
            if ("fit_high" in event) != (self.policy in ("ae_v2", "ae_v3", "ae_v4")):
                self.issues.add("reference_schema_mismatch")
            if on_time and self.phase == "ready":
                diagnostic = reference_diagnostic(self.adjusted, self.collection, self.centers, self.model)
                if self.policy in ("ae_v2", "ae_v3", "ae_v4"):
                    if (event.get("fit_high") != diagnostic["at_or_above_entry"] or
                            event.get("hf_comp") != bool(self.centers)):
                        self.issues.add("reference_mismatch")
                self.reference_checks.append(dict(summary_number=self.summaries, **diagnostic))
            if not event["valid"]:
                self.rejected += int(self.phase != "rejected")
                self.phase = self.last_phase = "rejected"
            elif self.phase != "ready":
                self.issues.add("invalid_fit_accepted")
        elif kind == "calibration_summary" and self.requested:
            self.requested = False
            self.phase = self.last_phase = "collecting" if event["valid"] else "rejected"
            self.last_mse = None
            self.rejected += int(not event["valid"])
        elif kind == "features":
            if (self.policy in ("ae_v3", "ae_v4")) != ("phase" in event):
                self.issues.add("phase_schema_mismatch")
            if self.policy in ("ae_v3", "ae_v4") and "phase" in event:
                # Independent v2 replay checks the frozen boot reference.
                # The C phase replay checks the LED and operating score.
                event = dict(event, state=event["base_state"], score_milli=event["base_milli"])
            self.feature(event)
        elif kind == "shadow":
            self.reports += 1
            if event.get("fit_state") != self.last_phase:
                self.issues.add("fit_phase_mismatch")
                return
            actual = event["fit_milli"]
            if self.last_mse is None or actual < 0:
                if (self.last_mse is None) != (actual < 0):
                    self.issues.add("fit_score_presence")
                return
            error = abs(actual / 1000 - self.last_mse)
            self.compared += 1
            self.max_error = max(self.max_error, error)
            if error > .00051 + 1e-5 * abs(self.last_mse):
                self.issues.add("fit_score_mismatch")

    def summary(self):
        if not self.compared:
            self.issues.add("no_adjusted_scores")
        if self.rejected:
            self.issues.add("fit_rejected")
        if self.requested or self.phase in ("collecting", "guard"):
            self.issues.add("fit_incomplete")
        extra = {}
        if self.auto:
            if not self.confirmed or not self.decisions:
                self.issues.add("auto_fit_incomplete")
            extra["reference_checks"] = self.reference_checks
            if self.policy in ("ae_v3", "ae_v4"):
                extra["decision_scope"] = "boot_reference_only"
            extra["decision"] = dict(policy=self.policy, summaries=self.summaries, checked=self.decisions,
                                     entries=self.alarms, recoveries=self.recoveries,
                                     max_abs_score_difference=self.max_decision_error)
        return dict(reports=self.reports, compared=self.compared, rejected=self.rejected, **extra,
                    max_abs_mse_difference=self.max_error if self.compared else None,
                    last_phase=self.phase, issues=sorted(self.issues))

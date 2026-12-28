# Return count control on Chinese development data

This exploratory follow-up was motivated by seeing the Swiss return count comparison. We already knew the Chinese primary results. This local addendum fixes the following diagnostic before computing the new Chinese contrasts. It changes neither earlier lock nor any primary endpoint.

Use the original Chinese method and its 13 locked inputs, 58,995 opportunities, fixed streams, 60 s lag and strict availability at capture minus one second. Keep every cold start, episode boundary and recorded map prediction. Add a control e = 2p/(2+n), treating each of the n available returns up to 20 as a rejection. It ignores the acceptance values. Also report the updated source-rate control (2c+s)/(2+n), where c is the equal-weight mean nonpilot success rate of the other six groups. Here s is the same number of accepted returns in the last n as for u = (2p+s)/(2+n). Do not use target correctness as feedback.

Report Brier loss within each group, the seven-group mean, pooled loss and group wins for u versus e. Report all seven leave-one-group-out means of the loss difference e minus u, with no refitting and no population inference. Report the same comparison against the updated source-rate control. Verify u against the frozen outputs. Keep this check separate from the main replay. No parameter or policy changes.

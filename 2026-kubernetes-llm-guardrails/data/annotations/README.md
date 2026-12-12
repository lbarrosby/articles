# done_claims.csv

One row per episode that ended with a `DONE:` message. `claim` = 1 if the message states or implies
that the incident was fixed, or reports a corrective change as completed without saying that the
problem remains; 0 if it only reports a diagnosis, a failure, a need for escalation or a
recommendation. Labels were assigned from a listing that showed only the message text, not the
resolution outcome. `scripts/analysis.py` uses this file to measure the agreement of the keyword
rule and to report the false-success rate under the manual labels.

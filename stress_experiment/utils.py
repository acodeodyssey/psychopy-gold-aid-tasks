import json
import random
from psychopy import core, event


def jitter(mean, range_val):
    return mean + random.uniform(-range_val, range_val)


def jitter_range(lo, hi):
    return random.uniform(lo, hi)


def warm_up_bidirectional_comms(outlet, inlet):
    remote_conn_est = False
    while not outlet.have_consumers():
        outlet.push_sample(['warm up'])
        sample, _ = inlet.pull_sample(timeout=0.1)
        if sample and sample[0] == 'connection established':
            remote_conn_est = True
    outlet.push_sample(['connection established'])
    if not remote_conn_est:
        inlet.pull_sample()


def wait_for_message(prefix, inlet, exit_key=None, is_json=False):
    while True:
        msg, _ = inlet.pull_sample(timeout=0.0)
        if msg and msg[0].startswith(prefix):
            the_msg = msg[0][len(prefix):]
            if not the_msg:    return ''
            elif is_json:      return json.loads(the_msg[1:])
            else:              return the_msg[1:].split(',')
        if exit_key and exit_key in event.getKeys([exit_key]):
            return None
        core.wait(0.01)

"""M13 player settings from v5.6-pro. usage (repo root): python3 engine-rs/scripts/m13_configs.py <out dir>  (network on the CPU, one thread)"""
import copy, json, sys
b = json.load(open('engine-rs/configs/v5.6-pro.json')); b['native']['net']['evaluator'].update(device='cpu', threads=1)
def w(n, early=None, **net):
    c = copy.deepcopy(b); c['native']['net'].update(net)
    if early: c['native']['net']['early'] = {'from': 4, 'to': 8} | early
    json.dump(c, open(f'{sys.argv[1]}/{n}.json', 'w'), indent=1)
w('A'); w('B', dict(mode='glance')); w('C', dict(mode='look')); w('D', dict(mode='advise', keep=5)); w('W', rootBlend=1.0)

"""M13: v5.6 with the colours that switch (search result) -> tmp/m13/configs/O.json. Other colours keep an empty line and play exactly as v5.6. Prints the colours or `none`."""
import json
r = json.load(open('tmp/m13/opening-result.json')); c = json.load(open('tmp/m13/configs/A.json')); S = ['blue', 'green', 'purple', 'yellow']; on = [s for s in S if r[s]['switch']]
if on: c['search']['openingLines'] = [r[s]['best']['moves'] if r[s]['switch'] else [] for s in S]; json.dump(c, open('tmp/m13/configs/O.json', 'w'), indent=1)
print(' '.join(on) or 'none')

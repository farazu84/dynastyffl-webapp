"""NFL contracts from Over The Cap, via nflverse's daily `historical_contracts` file.

source.py   download and parse the file
sync.py     match players and replace the stored contracts (daily)
cap_math.py release estimates (dead money, cap savings, outs)
summary.py  the profile's Contract tab payload
"""

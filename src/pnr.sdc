# SPDX-License-Identifier: MIT
# Keep LibreLane's clock, IO and timing margins. Up to four antenna
# protection cells shared a net in the two preceding routed designs.
source $::env(FALLBACK_SDC)
set_max_fanout 4 [current_design]

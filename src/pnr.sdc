# SPDX-License-Identifier: MIT
# Leave four spare loads during implementation. Late antenna repair can
# exceed that reserve, so independently check the final load counts.
source $::env(FALLBACK_SDC)
set_max_fanout 4 [current_design]

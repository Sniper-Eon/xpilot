"""G8 proposals only: controlsd/Panda own all vetoes and acknowledgement. No CAN transmission."""
import time

from openpilot.common.swaglog import cloudlog
from openpilot.tesla import plugins


class LongOwnerPolicy:
  def __init__(self, policies):
    self.policies = policies
    self.faulted = False
    self.shadow_time = 0
    self.shadow_mono = 0

  def __call__(self, ctx, CS):
    """ctx: available (verified ABI), owner (stock/sp), enabled, sp_accel; plugins may also read ctx.sm.
    """
    self.faulted = False
    sm = getattr(ctx, 'sm', None)
    if ctx.available and ctx.owner == 'sp' and sm is not None and 'carStateSP' in sm and getattr(sm, 'valid', {}).get('carStateSP', True):
      oem = sm['carStateSP'].teslaLongControl
      mono = int(oem.monoTime)
      now = time.monotonic_ns()
      if mono > 0 and mono != self.shadow_mono and 0 <= now - mono <= 100_000_000 and now - self.shadow_time >= 40_000_000:
        cloudlog.event('xpilot.long_owner_shadow', canMonoTime=mono,
                       accState=int(oem.accState), accelMin=float(oem.accelMin),
                       accelMax=float(oem.accelMax), counter=int(getattr(oem, 'counter', 0)), spAccel=ctx.sp_accel)
        self.shadow_time = now
        self.shadow_mono = mono
    if not ctx.available:
      return None
    desired = None
    if self.policies:
      obj = self.policies[0]
      ok, desired = plugins._call(self.policies, obj, 'desired', 'controlsd.long_owner', ctx, CS)
      if not ok:
        self.faulted = True
        return None
      if desired is not None and (type(desired) is not str or desired not in ('stock', 'sp')):
        self.faulted = True
        self.policies.clear()
        plugins.record_fault(obj.plugin_name, 'controlsd.long_owner.desired', ValueError(f'bad owner {desired!r}'))
        return None
    return desired

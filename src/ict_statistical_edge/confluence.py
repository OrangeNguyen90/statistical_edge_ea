"""CZ-ENGINE-001 causal OHLC zones, geometry and descriptive MTF context.

Operational research definitions, not evidence of institutional order flow.
No fitted probabilities, trade ranking, execution or risk override.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from itertools import combinations, product
from math import isfinite
from collections.abc import Iterable, Mapping

from .data import Bar, TF_MINUTES
from .entry import FrameEvidence, Structure, _structure, closed_window, number
from .signal_runtime import utc

CONTRACT = "cz-engine-v1"
LOOKBACK = 240
LIFETIME = 60
KINDS = ("FVG", "OB", "OTE", "IFVG", "BREAKER", "BPR")
ACTIVE = ("WAITING_RETEST", "TOUCHED", "PARTIALLY_MITIGATED")
WEIGHTS = {"htf":20, "liquidity":20, "spatial":20, "position":10,
           "structure":15, "intermarket":10, "time":5}


@dataclass(frozen=True)
class Zone:
    id: str
    timeframe: str
    kind: str
    direction: int
    lower: float
    upper: float
    created_at: datetime
    confirmed_at: datetime
    updated_at: datetime
    expires_at: datetime
    event_group: str
    parents: tuple[str, ...] = ()
    state: str = "WAITING_RETEST"
    touches: int = 0
    depth: float = 0.
    touched_at: datetime | None = None
    fully_filled_at: datetime | None = None
    invalidated_at: datetime | None = None
    last_overlap: bool = False

    def __post_init__(self) -> None:
        if self.timeframe not in {"M5","M15","H1","H4","D1"} or self.kind not in KINDS:
            raise ValueError("unknown frame or zone kind")
        if type(self.direction) is not int or self.direction not in (-1,1):
            raise ValueError("zone direction must be +1/-1")
        if number(self.lower,positive=True) >= number(self.upper,positive=True):
            raise ValueError("positive zone width required")
        for key in ("created_at","confirmed_at","updated_at","expires_at"):
            object.__setattr__(self,key,utc(getattr(self,key)))
        if not self.created_at < self.confirmed_at <= self.updated_at <= self.expires_at:
            raise ValueError("invalid zone chronology")
        if not self.id or not self.event_group or not isinstance(self.parents,tuple):
            raise ValueError("immutable source identity required")
        if self.state not in (*ACTIVE,"FULLY_MITIGATED","INVALIDATED","EXPIRED"):
            raise ValueError("invalid lifecycle state")
        if type(self.touches) is not int or self.touches < 0 or not 0 <= number(self.depth) <= 1:
            raise ValueError("invalid lifecycle metrics")


def _zone(tf: str, kind: str, d: int, lower: float, upper: float,
          origin: datetime, confirmed: datetime, group: str,
          parents: tuple[str,...] = ()) -> Zone:
    key = f"{tf}/{kind}/{d}/{int(origin.timestamp())}/{int(confirmed.timestamp())}"
    if parents:
        key += "|" + ";".join(parents)
    return Zone(key,tf,kind,d,lower,upper,origin,confirmed,confirmed,
                confirmed+timedelta(minutes=TF_MINUTES[tf]*LIFETIME),group,parents)


def advance(zone: Zone, bar: Bar, available: datetime) -> Zone:
    """Apply a subsequent closed bar, with invalidation before full-fill priority."""
    available=utc(available)
    if available <= zone.updated_at:
        raise ValueError("lifecycle time must advance")
    if zone.state in ("INVALIDATED","EXPIRED"):
        return zone
    if available >= zone.expires_at:
        return replace(zone,state="EXPIRED",updated_at=zone.expires_at)
    if available <= zone.confirmed_at:
        raise ValueError("formation bar is not a retest")
    for value in (bar.open,bar.high,bar.low,bar.close):
        number(value,positive=True)
    if (bar.low>min(bar.open,bar.close) or bar.high<max(bar.open,bar.close)
            or utc(bar.time)+timedelta(minutes=TF_MINUTES[zone.timeframe]) != available):
        raise ValueError("invalid lifecycle candle")
    overlap=bar.low<=zone.upper and bar.high>=zone.lower
    invalid=bar.close<zone.lower if zone.direction==1 else bar.close>zone.upper
    raw=(zone.upper-bar.low)/(zone.upper-zone.lower) if zone.direction==1 else (bar.high-zone.lower)/(zone.upper-zone.lower)
    depth=max(zone.depth,min(1.,max(0.,raw)))
    first=zone.touched_at or (available if overlap else None)
    touches=zone.touches+int(overlap and not zone.last_overlap and zone.fully_filled_at is None)
    full=zone.fully_filled_at or (available if depth>=1 else None)
    state=("INVALIDATED" if invalid else "FULLY_MITIGATED" if full else
           "PARTIALLY_MITIGATED" if depth>0 else "TOUCHED" if first else "WAITING_RETEST")
    return replace(zone,updated_at=available,state=state,depth=depth,touches=touches,
                   touched_at=first,fully_filled_at=full,last_overlap=overlap,
                   invalidated_at=available if invalid else None)


def _atr(bars: tuple[Bar,...], end: int) -> float:
    # 14 TRs strictly before end; TR at j also consumes j-1 close.
    value=sum(max(bars[j].high-bars[j].low,abs(bars[j].high-bars[j-1].close),
                  abs(bars[j].low-bars[j-1].close)) for j in range(end-14,end))/14
    if not isfinite(value) or value<=0:
        raise ValueError("invalid lagged ATR")
    return value


@dataclass(frozen=True)
class ZoneFrame:
    evidence: FrameEvidence
    atr: float
    structure: Structure | None
    zones: tuple[Zone,...]
    high_taken: bool | None
    low_taken: bool | None


def scan_frame(bars: Iterable[Bar], timeframe: str, asof: datetime) -> ZoneFrame:
    window,evidence=closed_window(bars,timeframe,asof,LOOKBACK)
    interval=timedelta(minutes=TF_MINUTES[timeframe])
    zones: dict[str,Zone]={}
    for i in range(15,len(window)):
        b=window[i]
        now=b.time+interval
        atr=_atr(window,i)
        prior=_structure(window[max(0,i-120):i],timeframe) if i>=120 else None
        break_d=0
        if prior:
            if b.close>prior.high.price and window[i-1].close<=prior.high.price:
                break_d=1
            elif b.close<prior.low.price and window[i-1].close>=prior.low.price:
                break_d=-1
        new=[]
        for key,z in tuple(zones.items()):
            if z.state in ("INVALIDATED","EXPIRED"):
                continue
            updated=advance(z,b,now)
            zones[key]=updated
            if updated.state=="INVALIDATED":
                kind="IFVG" if z.kind=="FVG" else "BREAKER" if z.kind=="OB" and break_d==-z.direction else None
                if kind:
                    new.append(_zone(timeframe,kind,-z.direction,z.lower,z.upper,z.created_at,now,
                                     f"{timeframe}/{int(now.timestamp())}",(z.id,)))
        d=1 if b.low-window[i-2].high>=.05*atr else -1 if window[i-2].low-b.high>=.05*atr else 0
        if d:
            lower,upper=(window[i-2].high,b.low) if d==1 else (b.high,window[i-2].low)
            group=f"{timeframe}/{int(now.timestamp())}"
            fvg=_zone(timeframe,"FVG",d,lower,upper,window[i-2].time,now,group)
            for old in tuple(zones.values()):
                if old.kind!="FVG" or old.direction==d or old.expires_at<=now:
                    continue
                low,high=max(old.lower,lower),min(old.upper,upper)
                if low<high:
                    new.append(_zone(timeframe,"BPR",d,low,high,min(old.created_at,fvg.created_at),
                                     now,group,(old.id,fvg.id)))
            new.append(fvg)
            span=b.high-b.low
            location=(b.close-b.low)/span if d==1 and span else (b.high-b.close)/span if span else 0
            if break_d==d and d*(b.close-b.open)>=atr and location>=.75:
                for j in range(i-1,max(-1,i-11),-1):
                    ob=window[j]
                    if d*(ob.close-ob.open)>=0:
                        continue
                    if not any(c.close<ob.low if d==1 else c.close>ob.high for c in window[j+1:i]):
                        new.append(_zone(timeframe,"OB",d,ob.low,ob.high,ob.time,now,group,(fvg.id,)))
                    break
        current=_structure(window[max(0,i-119):i+1],timeframe) if i>=119 else None
        if current and current.direction:
            d=current.direction
            lo,hi=current.low,current.high
            if (d==1 and lo.opened_at<hi.opened_at) or (d==-1 and hi.opened_at<lo.opened_at):
                r=hi.price-lo.price
                lower,upper=(hi.price-.79*r,hi.price-.62*r) if d==1 else (lo.price+.62*r,lo.price+.79*r)
                confirmed=max(lo.confirmed_at,hi.confirmed_at)
                # Generate only at actual confirmation, not when a rolling buffer starts.
                if confirmed==now:
                    new.append(_zone(timeframe,"OTE",d,lower,upper,min(lo.opened_at,hi.opened_at),
                                     now,f"{timeframe}/range/{int(lo.opened_at.timestamp())}/{int(hi.opened_at.timestamp())}"))
        for z in new:
            zones.setdefault(z.id,z)
    asof=utc(asof)
    for key,z in tuple(zones.items()):
        if z.state not in ("INVALIDATED","EXPIRED") and asof>=z.expires_at:
            zones[key]=replace(z,state="EXPIRED",updated_at=z.expires_at)
    structure=_structure(window[-120:],timeframe)
    high_taken=low_taken=None
    if structure:
        high_taken=any(b.high>structure.high.price for b in window if b.time>=structure.high.confirmed_at)
        low_taken=any(b.low<structure.low.price for b in window if b.time>=structure.low.confirmed_at)
    # Retain terminal records in the snapshot; consumers choose active candidates explicitly.
    return ZoneFrame(evidence,_atr(window,len(window)),structure,tuple(zones.values()),high_taken,low_taken)


@dataclass(frozen=True)
class Overlap:
    kind: str
    lower: float | None
    upper: float | None
    iou: float
    coefficient: float
    separation_atr: float
    width_atr: float


def spatial(intervals: tuple[tuple[float,float],...], atr: float,
            tolerance_atr: float=.10) -> Overlap:
    number(atr,positive=True)
    if number(tolerance_atr)<0 or not isinstance(intervals,tuple) or len(intervals)<2:
        raise ValueError("invalid spatial inputs")
    for low,high in intervals:
        if number(low,positive=True)>number(high,positive=True):
            raise ValueError("reversed interval")
    low=max(z[0] for z in intervals)
    high=min(z[1] for z in intervals)
    width=max(0.,high-low)
    ordered=sorted(intervals)
    start,end=ordered[0]
    union=0.
    for a,b in ordered[1:]:
        if a>end:
            union+=end-start
            start,end=a,b
        else:
            end=max(end,b)
    union+=end-start
    smallest=min(b-a for a,b in intervals)
    # NESTED means some smallest interval is contained in EVERY other interval.
    nested=any(all(c<=a and b<=d for c,d in intervals) for a,b in intervals)
    if width>0:
        kind="NESTED" if nested else "EXACT"
    elif low==high:
        kind="LEVEL"
    else:
        kind="PROXIMITY" if (low-high)/atr<=tolerance_atr else "NONE"
    metrics=(width/union if union else 0.,width/smallest if smallest else 0.,
             max(0.,low-high)/atr,width/atr)
    if not all(map(isfinite,metrics)):
        raise ValueError("nonfinite spatial metrics")
    return Overlap(kind,low if high>=low else None,high if high>=low else None,*metrics)


@dataclass(frozen=True)
class Confluence:
    id: str
    direction: int
    members: tuple[str,...]
    kinds: tuple[str,...]
    timeframes: tuple[str,...]
    available_at: datetime
    source_event_groups: int  # count of declared groups, NOT statistical independence
    geometry: Overlap


def combine(zones: tuple[Zone,...], atr: float, asof: datetime) -> tuple[Confluence,...]:
    asof=utc(asof)
    if len({z.id for z in zones})!=len(zones):
        raise ValueError("duplicate zone identities")
    active=[z for z in zones if z.state in ACTIVE and z.confirmed_at<=asof<z.expires_at]
    found=[]
    # Pairs and one explicitly registered triple; never infer a common zone from a chain.
    sets=list(combinations(active,2))
    sets.extend(product(*(tuple(z for z in active if z.kind==kind) for kind in ("OB","FVG","OTE"))))
    for group in sets:
        if len({z.direction for z in group})!=1 or len({(z.timeframe,z.kind) for z in group})<2:
            continue
        geometry=spatial(tuple((z.lower,z.upper) for z in group),atr)
        if geometry.kind=="NONE":
            continue
        ids=tuple(z.id for z in group)
        found.append(Confluence("&".join(ids),group[0].direction,ids,tuple(z.kind for z in group),
                                tuple(z.timeframe for z in group),max(z.confirmed_at for z in group),
                                len({z.event_group for z in group}),geometry))
    return tuple(found)


def research_score(groups: Mapping[str,float|None], *, penalty: float=0.) -> float | None:
    """Unvalidated weights; no missing-group reweighting or probability meaning."""
    if set(groups)!=set(WEIGHTS) or not 0<=number(penalty)<=100:
        raise ValueError("exact score groups and penalty 0..100 required")
    for value in groups.values():
        if value is not None and not 0<=number(value)<=1:
            raise ValueError("score component must be in [0,1]")
    if any(value is None for value in groups.values()):
        return None
    return max(0.,sum(WEIGHTS[key]*float(value) for key,value in groups.items())-penalty)


def mapping(base: str, custom: tuple[str,str,str]|None=None) -> tuple[str,str,str]:
    frames=custom if custom is not None else {"M5":("M5","H1","D1"),"M15":("M15","H4","D1")}.get(base)
    if not isinstance(frames,tuple) or len(frames)!=3 or frames[0]!=base:
        raise ValueError("unsupported base/mapping; default M5 or M15 required")
    if any(tf not in {"M5","M15","H1","H4","D1"} for tf in frames):
        raise ValueError("unsupported timeframe; no W1/MN1 approximation")
    sizes=[TF_MINUTES[tf] for tf in frames]
    if len(set(sizes))!=3 or sizes!=sorted(sizes):
        raise ValueError("distinct ascending mapping required")
    return frames


@dataclass(frozen=True)
class ConfluenceSnapshot:
    signal_time: datetime
    frames: tuple[ZoneFrame,...]
    confluences: tuple[Confluence,...]
    context_aligned: bool
    reason: str
    decision: str="NO TRADE"
    score: None=None
    probability: None=None
    confidence_interval: None=None
    expected_value: None=None
    sample_size: None=None
    smt: None=None
    temporal_context: None=None

    @property
    def execution_allowed(self) -> bool:
        return False


def observe_confluence(datasets: Mapping[str,Iterable[Bar]], base: str, asof: datetime,
                       custom: tuple[str,str,str]|None=None) -> ConfluenceSnapshot:
    asof=utc(asof)
    frames=mapping(base,custom)
    if set(datasets)!=set(frames):
        raise ValueError("missing or extra confluence frame")
    observations=tuple(scan_frame(datasets[tf],tf,asof) for tf in frames)
    if observations[0].evidence.available_at!=asof:
        raise ValueError("base must close at signal time")
    mtf,htf=observations[1].structure,observations[2].structure
    aligned=bool(mtf and htf and mtf.direction!=0 and mtf.direction==htf.direction)
    all_zones=tuple(z for f in observations for z in f.zones)
    overlaps=combine(all_zones,observations[0].atr,asof)
    valid=tuple(c for c in overlaps if aligned and c.direction==htf.direction and c.geometry.kind in ("EXACT","NESTED","LEVEL"))
    reason="research_zone_waiting_for_entry_and_evidence" if valid else "unaligned_context" if not aligned else "no_directional_intersection"
    return ConfluenceSnapshot(asof,observations,overlaps,aligned,reason,"WAIT" if valid else "NO TRADE")

#!/usr/bin/env python3
"""Linux UART to localhost TCP JSONL + bounded commands; use SSH forwarding."""
import argparse
import fcntl
import os
import selectors
import socket
import sys
import signal
import termios
import tty
import json
import time

from uart_decode import FrameParser, RecordEncoder
from uart_remote import Remote
from charge_profile import ProfileConfig
from load_fixture import Fixture
from cv_closed_loop import ConnectedCVTrial, NO_LOAD as CV_NO_LOAD, LOAD as CV_LOAD, TRANSIENT as CV_TRANSIENT, LOADED_SETPOINT as CV_LOADED_SETPOINT, PASSIVE_LOAD as CV_PASSIVE_LOAD, PASSIVE_TRANSIENT as CV_PASSIVE_TRANSIENT

HOST = "127.0.0.1"
PORT = 8765
MAX_CLIENTS = 8


class RxHealth:
    """Report UART silence separately from bytes without valid CRC frames."""
    def __init__(self, now, emit):
        self.emit = emit
        self.last_frame = self.last_report = now
        self.bytes = 0
        self.warned = False

    def received(self, count):
        self.bytes += count

    def frame(self, now):
        if self.warned:
            self.emit('UART valid frames resumed')
        self.last_frame = self.last_report = now
        self.bytes = 0
        self.warned = False

    def poll(self, now, clients):
        if now-self.last_frame < 3 or now-self.last_report < 3:
            return
        detail = (f'{self.bytes} UART bytes, no valid frame' if self.bytes
                  else 'no UART bytes in diagnostic interval')
        self.emit(f'UART stalled {now-self.last_frame:.1f}s: {detail}; TCP clients={clients}')
        self.bytes = 0
        self.last_report = now
        self.warned = True


def make_observer_parser():
    pending = bytearray()
    errors = gaps = 0
    previous = None
    def observer_rows(chunk):
        nonlocal errors, gaps, previous
        import re
        pending.extend(chunk)
        while b'\n' in pending:
            raw, _, rest = pending.partition(b'\n')
            pending[:] = rest
            extra={}
            retained_adc=False
            if diag_mode() and raw.count(b',')==15 and raw.split(b',')[-2]==b'77':
                retained_adc=True
                retained_original=raw
                parts=raw.split(b',')
                raw=b','.join(parts[:-2]+parts[-1:])
            if diag_mode():
                # Dual-PWM observer appends current echo/counts before CRC.
                dual=raw.count(b',') in (16,36)
                cc_echo=cc_counts=None
                if dual:
                    parts=raw.split(b',')
                    if not all(re.fullmatch(rb'[0-9]{1,5}', x) for x in parts[-3:-1]):
                        errors+=1
                        continue
                    cc_echo,cc_counts=map(int,parts[-3:-1])
                    if cc_echo>5000 or cc_counts>4095:
                        errors+=1
                        continue
                    dual_original=raw
                    raw=b','.join(parts[:-3]+parts[-1:])
                adc_extended=raw.count(b',')==34
                adc_fields=None
                if adc_extended:
                    fields=raw.split(b',')
                    if not all(re.fullmatch(rb'[0-9]{1,4}', x) for x in fields[14:-1]):
                        errors+=1
                        continue
                    adc_fields=list(map(int,fields[14:-1]))
                    original=raw
                    raw=b','.join(fields[:14]+fields[-1:])
                extended=raw.count(b',')==14
                cv=extended or raw.count(b',')==11
                pattern=rb'@[0-9]{1,5}(,[0-9]{1,4}){12},[0-9]{1,5},[0-9]{1,3}' if extended else rb'@[0-9]{1,5}(,[0-9]{1,4}){11}' if cv else rb'@[0-9]{1,5}(,[0-9]{1,4}){9}'
                if not re.fullmatch(pattern,raw):
                    errors+=1
                    continue
                body,check=raw.rsplit(b',',1)
                crc=0
                crc_body=(retained_original if retained_adc else dual_original if dual else original if adc_extended else raw).rsplit(b',',1)[0]
                for x in crc_body:
                    crc^=x
                    for _ in range(8):
                        crc=((crc<<1)^(7 if crc&128 else 0))&255
                if extended:
                    body,vs,vn,echo=body.rsplit(b',',3)
                    if max(int(vs),int(vn))>1023 or int(echo)>65535:
                        errors+=1
                        continue
                if cv:
                    body,r,d=body.rsplit(b',',2)
                    ref,duty=int(r),int(d)
                    if not 0<ref<1023 or duty>4096:
                        errors+=1
                        continue
                raw,a,b,c=body.rsplit(b',',3)
                lo,hi,slow=map(int,(a,b,c))
                if crc!=int(check) or not lo<=hi<=1023 or slow>1023:
                    errors+=1
                    continue
            if not re.fullmatch(rb'@[0-9]{1,5}(,[0-9]{1,4}){5}', raw):
                continue
            seq, cmd, acs, adj, psu, gate = map(int, raw[1:].split(b','))
            if seq>65535 or max(cmd,acs,adj,psu,gate)>1023:
                continue
            is_cv=diag_mode() and cv
            k=float(os.getenv('CHARGE05_CV_REF_MV','2500'))/ref if is_cv else 5070/1024
            ratio=61/11 if is_cv else 133/33
            if diag_mode():
                scale=k*ratio
                extra=dict(diag_errors=errors,diag_discontinuities=gaps,
                           psu_min_mv=round(lo*scale),psu_max_mv=round(hi*scale),
                           psu_pp_mv=round((hi-lo)*scale),psu_delta_mv=round((psu-slow)*scale))
            if is_cv:
                if dual:
                    extra.update(cccv_dual=True,cc_target_ma=cc_echo,cc_pwm_counts=cc_counts)
                if extended:
                    extra.update(vset_mv=0 if retained_adc else round(int(vs)*k),
                                 neg_mv=0 if retained_adc else round(int(vn)*k),echo_mv=int(echo))
                extra.update(cv_isolated=True,ref_adc=ref,pwm_counts=duty,vdd_mv=round(k*1024),
                             retained_adc_mode=retained_adc)
                if adc_fields is not None:
                    m,low,high,total,*pairs=adc_fields
                    codes,ticks=pairs[::2],pairs[1::2]
                    if (not 0<=m<86 or len(codes)!=8 or max(codes)>1023 or max(ticks)>4095
                            or (low,high,total)!=(min(codes),max(codes),sum(codes))
                            or (m>=54 and any(t//512!=((m-70) if m>=70 else (m-54))%8 or t%512>=128 for t in ticks))):
                        errors+=1
                        continue
                    if m<54:
                        ch=2+m//27
                        cfg=m%27
                        sample=(0,12,31)[cfg//9]
                        prev=(ch,7,5-ch)[cfg//3%3]
                        discard=(0,1,3)[cfg%3]
                        phase=None
                    else:
                        ch=prev=3 if m>=70 else 2
                        offset=m-70 if m>=70 else m-54
                        sample=0 if offset<8 else 12
                        discard=0
                        phase=offset%8
                    extra.update(cv_adc_capable=True, cv_adc=dict(mode=m,channel=ch,previous=prev,
                        sample_cycles=sample,discard=discard,phase_bin=phase,
                        codes=codes,trigger_ticks=ticks,min_adc=low,max_adc=high,sum_adc=total,
                        mean_adc=total/8,min_mv=round(low*k,3),max_mv=round(high*k,3),
                        mean_mv=round(total*k/8,3)),vset_adc=int(vs),neg_adc=int(vn),
                        psu_adc=psu,psu_min_adc=lo,psu_max_adc=hi,psu_slow_adc=slow,
                        wire=original.decode('ascii'))
            if diag_mode():
                gaps+=int(previous is not None and seq!=(previous+1)%65536)
                previous=seq
                extra.update(diag_errors=errors,diag_discontinuities=gaps)
            yield dict(seq=seq, observer=True, cmd_mv=round(cmd*k),
                       acs_mv=round(acs*k), adj_mv=round(adj*k),
                       psu_mv=round(psu*k*ratio), gate_mv=round(gate*k),
                       vdd_assumed_mv=None if is_cv else 5070, **extra)
        if len(pending)>256:
            if diag_mode(): errors+=1
            pending.clear()
    return observer_rows


class CVADCTrial:
    """Passive 30 s observation at 12 V equivalent, J2 physically open."""
    def __init__(self, client, row, now):
        self.client=client
        self.start=self.ping=now
        self.errors=row['diag_errors']
        self.gaps=row['diag_discontinuities']
        self.status='running'
        self.modes={}
        self.base=[]
        self.wire_bytes=0
        self.finished=None
        self.announced_start=self.announced_end=False
        self.terminal_report=None

    def finish(self, reason, now):
        if self.client is not None:
            self.client=None
            self.finished=now
            self.status=reason

    def observe(self, row, now):
        if self.client is None:
            return
        if (not row.get('cv_adc_capable') or row.get('echo_mv')!=12000
                or row['diag_errors']!=self.errors or row['diag_discontinuities']!=self.gaps):
            self.finish('UART/configuration interrupted',now)
            return
        if now-self.start<2:
            return
        a=row['cv_adc']
        data=self.modes.setdefault(a['mode'],[])
        data.append(a)
        self.base.append((now,row['vset_mv'],row['neg_mv'],row['psu_mv'],row['vdd_mv']))
        self.wire_bytes+=len(row['wire'])+1
        if now-self.start>=32:
            self.finish('complete' if len(self.modes) in (70,86) and min(map(len,self.modes.values()))>=3
                        else 'incomplete sweep',now)

    def report(self, now):
        if self.terminal_report is not None:
            return self.terminal_report
        result=dict(kind='CVADCTEST',status=self.status,run_id=self.start,
                    seconds=round(now-self.start,3), modes_seen=len(self.modes),frames=len(self.base))
        if self.client is not None:
            return result
        def stats(v):
            return dict(min=min(v),max=max(v),mean=sum(v)/len(v),pp=max(v)-min(v))
        modes=[]
        for m,rows in sorted(self.modes.items()):
            first=rows[0]
            item={k:first[k] for k in ('mode','channel','previous','sample_cycles','discard','phase_bin')}
            item.update(bursts=len(rows),samples=8*len(rows),
                        adc=stats([x for a in rows for x in a['codes']]),
                        burst_means_adc=stats([a['mean_adc'] for a in rows]),
                        burst_means_mv=stats([a['mean_mv'] for a in rows]),
                        worst_intra_burst_pp_adc=max(a['max_adc']-a['min_adc'] for a in rows),
                        trigger_ticks=stats([x for a in rows for x in a['trigger_ticks']]))
            if first['phase_bin'] is None and first['previous']==first['channel'] and first['discard']==0:
                # One conversion < one PWM period for these modes.
                intervals=[(b-a)%4096 for r in rows for a,b in zip(r['trigger_ticks'],r['trigger_ticks'][1:])]
                if min(intervals)>0:
                    item['observed_trigger_interval_us']=stats([v/20 for v in intervals])
                    item['observed_trigger_rate_hz']=20e6/(sum(intervals)/len(intervals))
            modes.append(item)
        result['modes']=modes
        by_mode={m['mode']:m for m in modes}
        result['phase_profiles']=[]
        for start in (54,62,70,78):
            bins=[by_mode[m] for m in range(start,start+8) if m in by_mode]
            if bins:
                means=[m['burst_means_mv']['mean'] for m in bins]
                result['phase_profiles'].append(dict(channel=bins[0]['channel'],sample_cycles=bins[0]['sample_cycles'],
                    bins=[dict(phase_bin=m['phase_bin'],mean_mv=m['burst_means_mv']['mean'],
                               bursts=m['bursts']) for m in bins],
                    phase_mean_pp_mv=max(means)-min(means),complete=len(bins)==8))
        result['mux_contrasts']=[]
        for m in modes:
            if m['phase_bin'] is not None or m['previous']==m['channel']:
                continue
            index=m['mode']
            ref=index-(index%27//3%3)*3
            if ref in by_mode:
                result['mux_contrasts'].append(dict(mode=index,same_channel_mode=ref,
                    mean_delta_mv=m['burst_means_mv']['mean']-by_mode[ref]['burst_means_mv']['mean']))
        if self.base:
            elapsed=self.base[-1][0]-self.base[0][0]
            result.update(capture_seconds=elapsed,received_fps=(len(self.base)-1)/elapsed if elapsed else 0,
                          received_extra_samples_s=8*len(self.base)/elapsed if elapsed else 0,
                          wire_bytes=self.wire_bytes,uart_payload_bytes_s=self.wire_bytes/elapsed if elapsed else 0,
                          **{k:stats([r[i] for r in self.base]) for i,k in enumerate(
                          ('vset_mv','neg_mv','psu_mv','vdd_mv'),1)})
        self.terminal_report=result
        return result


def diag_mode():
    return os.getenv('CHARGE05_OBSERVER')=='1' and os.getenv('CHARGE05_DIAG')=='1'

def open_uart(device):
    fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        fcntl.ioctl(fd, termios.TIOCEXCL)
        tty.setraw(fd)
        attrs = termios.tcgetattr(fd)
        attrs[0] &= ~(termios.IXON | termios.IXOFF | termios.IXANY)
        attrs[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB |
                      getattr(termios, "CRTSCTS", 0))
        attrs[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
        attrs[4] = attrs[5] = termios.B9600
        attrs[6][termios.VMIN] = 1
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        if diag_mode():
            import struct
            b=bytearray(44)
            fcntl.ioctl(fd,0x802c542a,b)
            flags=struct.unpack_from('=I',b,8)[0]
            struct.pack_into('=I',b,8,(flags & ~0x100f)|0x1000)
            struct.pack_into('=II',b,36,250000,250000)
            fcntl.ioctl(fd,0x402c542b,b)
            fcntl.ioctl(fd,0x802c542a,b)
            if struct.unpack_from('=II',b,36)!=(250000,250000):
                raise OSError('UART rate readback failed')
        return fd
    except BaseException:
        os.close(fd)
        raise


def listen(port):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, port))
        server.listen(MAX_CLIENTS)
        server.setblocking(False)
        return server
    except BaseException:
        server.close()
        raise


def serve(fd, server, stop=None, profile_config=None, fixture=None):
    parser, encoder = FrameParser(), RecordEncoder()
    passive = os.environ.get('CHARGE05_OBSERVER') == '1'
    pending = bytearray()
    observer_rows = make_observer_parser()
    clients = set()
    buffers = {}
    def transmit(packet):
        try:
            if passive: return False
            return os.write(fd, packet)==len(packet)
        except OSError:
            return False # no renewal on the MCU if the link is gone
    remote = Remote(transmit, profile_config, None if passive else fixture)
    from load_fixture import OFF, BOTH
    ready=bool(passive and fixture and fixture.single and fixture.pwm is not None and fixture.pwm.hz==500)
    owner=None
    deadline=ping=sample=0.0
    seq=None
    duty=0
    cvtest={}
    adc_trial=None
    cv_trial=None
    row={}
    cv_plan=[12000,10000,14400,None,None,12000]
    def finish_cv(reason):
        cvtest.update(status=reason,client=None)
    def cv_tick(row,stamp):
        if cvtest.get('client') is not None:
            idx=cvtest['index']
            if 'echo_mv' not in row or row['diag_errors']!=cvtest['errors'] or row['diag_discontinuities']!=cvtest['gaps']:
                finish_cv('UART interrupted')
            elif stamp-cvtest['start']>5:
                finish_cv('echo timeout')
            elif row['echo_mv']==cv_plan[idx]:
                t=cvtest.setdefault('ack',stamp)
                if stamp-t>=1.4:
                    cvtest['samples'].append(row.copy())
                if stamp-t>=1.8:
                    import statistics
                    batch=cvtest['samples']
                    m={k:statistics.median(p[k] for p in batch) for k in ('echo_mv','pwm_counts','vdd_mv','psu_mv','vset_mv','neg_mv','cmd_mv','ref_adc','gate_mv','adj_mv')}
                    m['n']=len(batch)
                    m['set_pp']=max(p['vset_mv'] for p in batch)-min(p['vset_mv'] for p in batch)
                    m['tracking_error_mv']=round(m['vset_mv']-m['echo_mv']*11/61,1)
                    if idx==0:
                        base=int(m['psu_mv'])
                        cvtest['baseline_mv']=base
                        cv_plan[3:5]=[base-1500,base+1500]
                    m['baseline_mv']=cvtest['baseline_mv']
                    m['psu_delta_baseline_mv']=m['psu_mv']-m['baseline_mv']
                    m['sense_mv']=round(m['psu_mv']*11/61,1)
                    m['pwm_error_counts']=round(m['pwm_counts']-m['echo_mv']*4096*55/(183*max(1,m['vdd_mv'])),1)
                    cvtest['results'].append(m)
                    if idx==0 and not 0<=cv_plan[3]<cv_plan[4]<=65535:
                        finish_cv('baseline cannot be bracketed')
                    elif idx+1==len(cv_plan):
                        a,b=cvtest['results'][3:5]
                        direction=a['echo_mv']<a['psu_mv'] and b['echo_mv']>b['psu_mv'] and a['cmd_mv']>b['cmd_mv'] and a['neg_mv']<a['psu_mv']*11/61 and b['neg_mv']>b['psu_mv']*11/61
                        finish_cv('direction confirmed' if direction else 'check polarity or fixture')
                    else:
                        cvtest.update(index=idx+1,start=stamp,samples=[])
                        cvtest.pop('ack',None)
                        control(cvtest['client'],b'CV %d'%cv_plan[idx+1],stamp)
        if cvtest:
            row['cv_check']=dict(status=cvtest['status'],step=cvtest['index']+1)
            if cvtest['client'] is None:
                row['cv_check']['results']=cvtest['results']
                if stamp-cvtest.setdefault('done',stamp)>1: cvtest.clear()
    cv_link=False
    valid=False
    def cv_send(mv):
        # Existing cv-isolated wire protocol; a write is not a physical ACK.
        if type(mv) is not int or not 0<=mv<=65535:
            return False
        frame=bytes((165,mv>>8,mv&255))
        crc=165
        for byte in frame[1:]:
            crc^=byte
            for _ in range(8):
                crc=((crc<<1)^(7 if crc&128 else 0))&255
        try:
            return os.write(fd,frame+bytes([crc]))==4
        except OSError:
            return False
    def off():
        nonlocal owner,duty
        if fixture is not None: fixture.set(OFF)
        owner=None
        duty=0
    if passive and fixture is not None: off()
    def guard(now):
        if owner is not None and (now>=deadline or now-ping>=1 or now-sample>=0.5 or not valid):
            off()
    def control(conn,line,now):
        nonlocal owner,deadline,ping,duty,adc_trial,cv_trial
        guard(now)
        if cv_trial is not None and cv_trial.client is not None:
            if line in (b'STOP',b'FIXTURE OFF'):
                cv_trial.finish('operator STOP (PSU remains powered)',now)
                off()
            elif line==b'PING' and conn is cv_trial.client:
                cv_trial.ping=now
            return  # Exclusive ownership; never accept ad-hoc CV/load commands.
        connected_ready=(cv_link and valid and now-sample<0.5
                         and not cvtest.get('client') and adc_trial is None
                         and owner is None and not duty and row.get('cv_adc_capable')
                         and row.get('echo_mv')==12000
                         and (fixture is None or fixture.mask==OFF and fixture.duty==0))
        loaded_ready=(fixture is not None
                      and fixture.single and not fixture.failed and not fixture.closed
                      and getattr(fixture.pwm,'hz',None)==500)
        if line in (b'CVCLOSEDNOLOAD',b'CVCLOSEDLOAD',b'CVCLOSEDTRANSIENT',b'CVCLOSEDSETPOINT',b'CVPASSIVELOAD',b'CVPASSIVETRANSIENT'):
            if connected_ready and (line==b'CVCLOSEDNOLOAD' or loaded_ready):
                kind={b'CVCLOSEDNOLOAD':CV_NO_LOAD,b'CVCLOSEDLOAD':CV_LOAD,
                      b'CVCLOSEDTRANSIENT':CV_TRANSIENT,
                      b'CVCLOSEDSETPOINT':CV_LOADED_SETPOINT,
                      b'CVPASSIVELOAD':CV_PASSIVE_LOAD,
                      b'CVPASSIVETRANSIENT':CV_PASSIVE_TRANSIENT}[line]
                cv_trial=ConnectedCVTrial(kind,conn,row,now,cv_send,
                                           fixture if kind!=CV_NO_LOAD else None)
            return
        if adc_trial is not None and adc_trial.client is not None:
            if line in (b'STOP',b'FIXTURE OFF'):
                adc_trial.finish('stopped',now)
                off()
            elif line==b'PING' and conn is adc_trial.client:
                adc_trial.ping=now
            return
        if (line==b'CVADCTEST' and cv_link and valid and now-sample<0.5
                and not cvtest.get('client') and owner is None and not duty
                and row.get('cv_adc_capable') and row.get('echo_mv')==12000):
            adc_trial=CVADCTrial(conn,row,now)
        elif line==b'CVJ2TEST' and cv_link and not cvtest.get('client') and not duty and 'echo_mv' in row:
            cvtest.clear()
            cvtest.update(client=conn,start=now,index=0,samples=[],results=[],status='running',errors=row['diag_errors'],gaps=row['diag_discontinuities'])
            control(conn,b'CV 12000',now)
        elif line in (b'STOP',b'FIXTURE OFF'):
            if cvtest.get('client') is not None: finish_cv('stopped')
            off()
        elif cv_link and line.startswith(b'CV ') and line[3:].isdigit() and len(line)<=8:
            cv_send(int(line[3:]))
        elif line==b'PING' and conn is owner:
            ping=now
        elif ready and owner is None and valid and now-sample<0.5:
            import re
            match=re.fullmatch(rb'FIXTURE LOAD ([1-9]0|100) ([1-9]|10)',line)
            if match:
                value,seconds=map(int,match.groups())
                fixture.set(BOTH,value)
                owner,duty,deadline,ping=conn,value,now+seconds,now
    rx_health = RxHealth(time.monotonic(), lambda msg: print(msg, file=sys.stderr, flush=True))
    with selectors.DefaultSelector() as sel:
        sel.register(fd, selectors.EVENT_READ, "uart")
        sel.register(server, selectors.EVENT_READ, "listen")

        def drop(conn):
            sel.unregister(conn)
            clients.discard(conn)
            buffers.pop(conn, None)
            if passive and adc_trial is not None and conn is adc_trial.client: adc_trial.finish('disconnected',time.monotonic())
            if passive and conn is cvtest.get('client'): finish_cv('disconnected')
            if passive and cv_trial is not None and conn is cv_trial.client:
                cv_trial.finish('controlling client disconnected',time.monotonic())
            if passive and conn is owner: off()
            remote.disconnect(conn, time.monotonic())
            conn.close()

        try:
            while stop is None or not stop.is_set():
                for key, _ in sel.select(timeout=0.2):
                    if key.data == "listen":
                        try:
                            conn, _ = server.accept()
                        except BlockingIOError:
                            continue
                        if len(clients) >= MAX_CLIENTS:
                            conn.close()
                            continue
                        conn.setblocking(False)
                        clients.add(conn)
                        buffers[conn] = bytearray()
                        sel.register(conn, selectors.EVENT_READ, "client")
                    elif key.data == "uart":
                        try:
                            chunk = os.read(fd, 4096)
                        except BlockingIOError:
                            continue
                        if not chunk:
                            raise OSError("UART disconnected")
                        rx_health.received(len(chunk))
                        for payload in (observer_rows(chunk) if passive else parser.feed(chunk)):
                            rx_health.frame(time.monotonic())
                            row = payload if passive else remote.observe(json.loads(encoder.encode(payload)), time.monotonic())
                            if passive:
                                stamp=time.monotonic()
                                guard(stamp)
                                cv_link=row.get("cv_isolated",False)
                                cv_tick(row,stamp)
                                if row.get('cv_adc_capable'):
                                    row['bridge_monotonic_s']=stamp
                                if cv_trial is not None:
                                    cv_trial.observe(row,stamp)
                                    if cv_trial.finished is None or stamp-cv_trial.finished<=1:
                                        row['cv_closed_check']=cv_trial.report(stamp)
                                        row['test_kind']=cv_trial.kind
                                        row['test_state']=('RUNNING' if cv_trial.client is not None
                                            else 'DONE' if cv_trial.status=='complete' else 'FAILED')
                                        row['event']=[]
                                        if not cv_trial.announced_start:
                                            row['event'].append('TEST_START')
                                            cv_trial.announced_start=True
                                        if cv_trial.finished is not None and not cv_trial.announced_end:
                                            row['event'].append('TEST_END')
                                            cv_trial.announced_end=True
                                    else:
                                        cv_trial=None
                                if adc_trial is not None:
                                    adc_trial.observe(row,stamp)
                                    if adc_trial.finished is None or stamp-adc_trial.finished<=1:
                                        row['cv_adc_check']=adc_trial.report(stamp)
                                        row['test_kind']='cv_adc'
                                        row['test_state']=('RUNNING' if adc_trial.client is not None
                                            else 'DONE' if adc_trial.status=='complete' else 'FAILED')
                                        row['event']=[]
                                        if not adc_trial.announced_start:
                                            row['event'].append('TEST_START')
                                            adc_trial.announced_start=True
                                        if adc_trial.finished is not None and not adc_trial.announced_end:
                                            row['event'].append('TEST_END')
                                            adc_trial.announced_end=True
                                    else:
                                        adc_trial=None
                                valid=(seq is not None and (row['seq']-seq)%65536==1
                                       and stamp-sample<0.5 and 8000<=row['psu_mv'])
                                seq,sample=row['seq'],stamp
                                guard(stamp)
                                ready_cv=bool(cv_link and valid and row.get('cv_adc_capable')
                                              and row.get('echo_mv')==12000 and owner is None and not duty
                                              and adc_trial is None and not cvtest.get('client')
                                              and (cv_trial is None or cv_trial.client is None)
                                              and (fixture is None or fixture.mask==OFF and fixture.duty==0))
                                ready_load=bool(ready_cv
                                                and fixture is not None and fixture.single
                                                and not fixture.closed and not fixture.failed
                                                and getattr(fixture.pwm,'hz',None)==500)
                                row.update(load_ready=ready and valid,load_pwm=ready,load_pct=duty,
                                           cv_closed_capable=ready_cv,cv_closed_load_capable=ready_load)
                            line = (json.dumps(row, separators=(",", ":")) + "\n").encode("ascii")
                            for conn in tuple(clients):
                                try:
                                    conn.sendall(line)
                                except OSError:
                                    # Do not let slow clients block UART reading.
                                    drop(conn)
                    else:
                        conn = key.fileobj
                        if conn not in clients:
                            continue
                        try:
                            data = conn.recv(4096)
                        except BlockingIOError:
                            continue
                        except OSError:
                            drop(conn)
                            continue
                        if not data:
                            drop(conn)
                            continue
                        buf = buffers[conn]
                        buf.extend(data)
                        if len(buf) > 256:
                            drop(conn)
                            continue
                        while b"\n" in buf:
                            line, _, rest = buf.partition(b"\n")
                            buf[:] = rest
                            (control if passive else remote.command)(conn, bytes(line), time.monotonic())
                now = time.monotonic()
                if passive:
                    guard(now)
                    if adc_trial is not None and adc_trial.client is not None:
                        if now-sample>1 or now-adc_trial.ping>2:
                            adc_trial.finish('telemetry or heartbeat lost',now)
                    if cvtest.get('client') is not None and now-sample>1: finish_cv('telemetry lost')
                    if cv_trial is not None: cv_trial.poll(now)
                else: remote.poll(now)
                rx_health.poll(now, len(clients))
        finally:
            if cv_trial is not None and cv_trial.client is not None:
                cv_trial.finish('bridge shutdown',time.monotonic())
            if passive: off()
            else: remote.fixture_off()
            for conn in tuple(clients):
                drop(conn)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--device", default="/dev/ttyS3")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--profile-config", default=os.environ.get("CHARGE05_PROFILE_CONFIG"),
                    help="local JSON bench profile; no auto-start")
    ap.add_argument('--fixture-chip', default=os.environ.get('CHARGE05_FIXTURE_CHIP'),
                    help='explicit H3 GPIO device; absent means disabled')
    ap.add_argument('--fixture-pwm', action='store_true', default=os.environ.get('CHARGE05_FIXTURE_PWM')=='1')
    args = ap.parse_args()
    if os.environ.get('CHARGE05_OBSERVER') == '1':
        # PWM remains explicit; no GPIO fallback.
        args.fixture_chip = args.profile_config = None
    if args.fixture_pwm and os.path.realpath(args.device)!='/dev/ttyS3':
        ap.error('PWM0 requires migrated UART3 /dev/ttyS3')
    try:
        profile_config = ProfileConfig.from_json(args.profile_config) if args.profile_config else None
    except (OSError, ValueError, TypeError) as exc:
        ap.error(f"invalid bench config: {exc}")
    fixture = None
    if args.fixture_pwm or args.fixture_chip:
        try:
            fixture = Fixture.open_single() if args.fixture_pwm else Fixture.open(args.fixture_chip)
            print('Fixture commanded OFF: '+('single PA5 PWM0 load' if args.fixture_pwm else args.fixture_chip),
                  file=sys.stderr, flush=True)
        except (ImportError, OSError, ValueError, RuntimeError) as exc:
            ap.error(f'fixture GPIO unavailable: {exc}')
    def terminate(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, terminate)
    fd = None
    try:
        fd = open_uart(args.device)
        with listen(args.port) as server:
            print(f"{args.device}: {250000 if diag_mode() else 9600} 8N1 -> {HOST}:{args.port} JSONL",
                  file=sys.stderr, flush=True)
            serve(fd, server, profile_config=profile_config, fixture=fixture)
    except KeyboardInterrupt:
        pass
    finally:
        if fixture is not None:
            fixture.close()
        if fd is not None:
            os.close(fd)


if __name__ == "__main__":
    main()

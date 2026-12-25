"""Run using monitor/.venv/bin/python monitor/check_observer_gui.py."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import json
import time
from argparse import Namespace
from uart_gui import LiveState, Dashboard, pg

def main():
    app=pg.mkQApp('Observer regression')
    state=LiveState(None,None)
    window=Dashboard(Namespace(host='localhost',port=8765,snapshots=False),state,None)
    start=time.monotonic()-0.3
    for i,seq in enumerate((65535,0,1,3)):
        row=dict(observer=True,seq=seq,psu_mv=12050,cmd_mv=663,adj_mv=665,
                 gate_mv=1792,acs_mv=2545,vdd_assumed_mv=5070)
        state.ingest(json.dumps(row).encode(),start+i*.09,None)
        window.render()
        app.processEvents()
    assert state.gaps==1 and state.invalid==0
    assert window.values['out'].text()=='12.050 V'
    assert window.values['acs'].text()=='2.545 V'
    for index,expected in ((0,12.05),(4,2.545),(5,1.792),(6,.663),(10,.665),(11,2)):
        assert abs(window.traces[index].yData[-1]-expected)<1e-6
    window.pause.setChecked(True)
    window.render()
    assert 'PAUSED' in window.status.text()
    print('Observer GUI OK')

if __name__=='__main__':
    main()

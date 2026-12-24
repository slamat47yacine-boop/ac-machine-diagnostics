"""Headless callback integration test (mock Tk widgets, real Matplotlib figures).
This tests the workflows, not platform-specific GUI rendering."""
import os,tempfile,unittest
from unittest.mock import patch
from matplotlib.backends.backend_agg import FigureCanvasAgg
from acdiag import main as ui
from acdiag.shared import ui as common_ui

class Var:
    def __init__(self,*a,value='',**k):self.v=value;self.callbacks=[]
    def get(self):return self.v
    def set(self,x):
        self.v=x
        for fn in self.callbacks:fn()
    def trace_add(self,mode,callback):self.callbacks.append(callback)

class Widget:
    def __init__(self,*a,**kw):self.options=kw;self.rows=[];self.body='';self.selected=None;self.tasks={};self.seq=0
    def __getattr__(self,k):return lambda *a,**kw:None
    def winfo_screenwidth(self):return 1366
    def winfo_screenheight(self):return 768
    def winfo_children(self):return []
    def configure(self,*args,**kw):self.options.update(kw)
    config=configure
    def insert(self,*a,**kw):
        if 'values' in kw:self.rows.append(kw['values']);return len(self.rows)
        if len(a)>1:self.body+=str(a[1])
    def delete(self,*a):self.rows=[];self.body=''
    def get_children(self):return tuple(range(len(self.rows)))
    def select(self,*a):
        if a:self.selected=a[0]
        return self.selected
    def after(self,delay,fn):
        self.seq+=1;self.tasks[self.seq]=fn;return self.seq
    def after_cancel(self,key):self.tasks.pop(key,None)
    def flush(self):
        tasks=list(self.tasks.values());self.tasks.clear()
        for fn in tasks:fn()

class MockScrollPage(Widget):
    def __init__(self,*a,**kw):super().__init__(*a,**kw);self.page=Widget()

class Canvas(FigureCanvasAgg):
    def __init__(self,f,master=None):super().__init__(f);self.widget=Widget()
    def get_tk_widget(self):return self.widget
    def draw_idle(self):self.draw()

class Integration(unittest.TestCase):
    def test_live_and_graph_workflow(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'LOCALAPPDATA':tmp}):
            with patch.multiple(ui.tk,Frame=Widget,Label=Widget,Button=Widget,Text=Widget,Toplevel=Widget,StringVar=Var,BooleanVar=Var),patch.multiple(ui.ttk,Style=Widget,Frame=Widget,Label=Widget,Button=Widget,Entry=Widget,Combobox=Widget,Scrollbar=Widget,Treeview=Widget,Checkbutton=Widget,Panedwindow=Widget,Notebook=Widget),patch.object(ui,'ScrollPage',MockScrollPage),patch.object(common_ui,'FigureCanvasTkAgg',Canvas),patch.object(common_ui,'NavigationToolbar2Tk',Widget):
                root=Widget();a=ui.App(root)
                try:
                    self.assertIn('Awaiting operating',a.evidence.body)
                    a.demo(False);root.flush();self.assertIn('Current magnitude imbalance',a.evidence.body)
                    first=a.evidence.body
                    for k in ('ia','ib','ic'):a.form[k].set('10')
                    root.flush()
                    self.assertNotEqual(first,a.evidence.body);self.assertNotIn('Current magnitude imbalance',a.evidence.body)
                    a.demo(True);root.flush()
                    self.assertIsNotNone(a.case_model['values'].get('terminal_r'))
                    a.generate_case_graphs()
                    st=a._graph_controls['Asynchronous']['state']
                    self.assertIsNotNone(st['reference']);self.assertIn('active_W',st['point'])
                    self.assertIsNotNone(a.circle_data)
                    a.open_live_graphs()
                    self.assertIn('Equation-based case waveform',a._time_frames)
                    self.assertIn('instantaneous_P_W',a._time_frames['Equation-based case waveform'])
                    a.time_channel.set('instantaneous_P_W');a.draw_time_series()
                    a.play_time_series();self.assertGreater(a._time_position,0)
                    a.pause_time_series();self.assertFalse(a._time_running)
                    st=a._graph_controls['Asynchronous'];st['x'].set('speed_rpm');st['y'].set('torque_Nm');st['draw']()
                    self.assertTrue(st['figure'].axes[0].has_data())
                    a.open_case_field();self.assertTrue(a.field_config['ia']>0)
                    # Change to synchronous case; previously generated induction data must not leak.
                    for k in a.form:a.form[k].set('')
                    for k,v in dict(family='Synchronous',mode='Generator',connection='Y',rotor='Salient pole',saturation='Unsaturated',origin='User measured',frequency=60,pole_pairs=2,rated_voltage=400,rated_current=24,parameter_unit='Per-unit',rs=.02,xd=1.2,xq=.7,va=400,ia=24,pf=.95,reactive_direction='Inductive',threshold=5).items():a.form[k].set(v)
                    a.balanced.set(True);root.flush();a.generate_case_graphs()
                    self.assertIn('Kapp',a.sync_info.body)
                    self.assertIsNotNone(a._graph_controls['Synchronous']['state']['reference'])
                    self.assertLess(a.case_model['values']['active_W'],0)
                    a.form['ia'].set('invalid');root.flush();self.assertIsNone(a.case_model);self.assertIn('valid',a.evidence.body)
                finally:a.close()

if __name__=='__main__':unittest.main()

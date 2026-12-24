# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Consistent palette, input widgets and plots for all seven pages."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

BG='#edf2f6'; NAV='#142a3d'; INK='#18374c'; ACCENT='#136d83'; BLUE='#2779b7'; ORANGE='#c87b2a'
def show(v): return 'Unknown' if v is None or (isinstance(v,(float,np.floating)) and not np.isfinite(v)) else f'{v:.6g}' if isinstance(v,(int,float,np.number)) else str(v)
def numeric(s,required=False):
    text=str(s).strip()
    if not text:
        if required: raise ValueError('Complete the required input fields.')
        return None
    if ',' in text and '.' not in text and text.count(',')==1:
        text=text.replace(',','.')
    n=float(text)
    if not np.isfinite(n): raise ValueError('Numbers must be finite.')
    return n
def file_dialog(title='Open data'):
    return filedialog.askopenfilename(title=title,filetypes=[('Data files','*.csv *.xlsx *.dat'),('All files','*.*')])
def text_set(w,s):
    w.configure(state='normal');w.delete('1.0','end');w.insert('1.0',s);w.configure(state='disabled')
def table(parent,cols,widths=None):
    frame=ttk.Frame(parent); frame.pack(fill='both',expand=True)
    t=ttk.Treeview(frame,columns=cols,show='headings',height=9); y=ttk.Scrollbar(frame,command=t.yview);x=ttk.Scrollbar(frame,orient='horizontal',command=t.xview)
    t.configure(yscrollcommand=y.set,xscrollcommand=x.set);t.grid(row=0,column=0,sticky='nsew');y.grid(row=0,column=1,sticky='ns');x.grid(row=1,column=0,sticky='ew');frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
    for index,c in enumerate(cols):t.heading(c,text=c);t.column(c,width=widths[index] if widths else 130,minwidth=70)
    t.tag_configure('odd',background='#f1f6f8'); return t
def fill(t,rows):
    t.delete(*t.get_children())
    for j,r in enumerate(rows):t.insert('', 'end',values=[show(v) for v in r],tags=('odd',) if j%2 else ())
def txt(parent,height=6):
    w=tk.Text(parent,height=height,wrap='word',font=('Segoe UI',10),bg='white',fg=INK,relief='flat',padx=10,pady=8,state='disabled');w.pack(fill='both',expand=False,pady=(4,6));return w
def fig_panel(parent,toolbar=True):
    f=Figure(figsize=(7.2,3.6),layout='constrained',facecolor='white'); can=FigureCanvasTkAgg(f,master=parent)
    if toolbar: NavigationToolbar2Tk(can,parent,pack_toolbar=True).update()
    can.get_tk_widget().pack(fill='both',expand=True); return f,can
def line(ax,x,y,label,color=BLUE,**kw):ax.plot(x,y,label=label,color=color,**kw)
def axis(ax,xlabel,ylabel):
    ax.set(xlabel=xlabel,ylabel=ylabel);ax.grid(alpha=.2)
    if ax.get_legend_handles_labels()[0]:ax.legend(fontsize=8)
def inputs(parent,items,columns=3):
    vs={}; frame=ttk.Frame(parent);frame.pack(fill='x',pady=4)
    for j,(k,label,value) in enumerate(items):
        r=j//columns;c=j%columns; v=tk.StringVar(value=value);vs[k]=v
        ttk.Label(frame,text=label,wraplength=155).grid(row=2*r,column=c,sticky='w',padx=4,pady=(2,0))
        if isinstance(value,tuple):
            v.set(value[0]);w=ttk.Combobox(frame,values=value,textvariable=v,state='readonly',width=14)
        else:w=ttk.Entry(frame,textvariable=v,width=14)
        if not isinstance(value,tuple):v.entry_widget=w
        w.grid(row=2*r+1,column=c,sticky='ew',padx=4,pady=(0,2));frame.columnconfigure(c,weight=1)
    return vs
def lock_inputs(parent,variables,editable=()):
    targets={str(v) for k,v in variables.items() if k not in editable}
    def walk(w):
        children=w.winfo_children()
        if not children:return
        for child in children:
            if child.winfo_class() in ('TEntry','TCombobox'):
                if str(child.cget('textvariable')) in targets:child.configure(state='readonly')
            walk(child)
    walk(parent)

def bar(parent,items):
    row=ttk.Frame(parent);row.pack(fill='x',pady=5)
    for title,fn in items:ttk.Button(row,text=title,command=fn).pack(side='left',padx=(0,6))
    return row

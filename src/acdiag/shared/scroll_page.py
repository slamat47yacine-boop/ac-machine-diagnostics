# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Scroll both axes without clipping Matplotlib or lower controls."""
import tkinter as tk
from tkinter import ttk
from .ui import BG

class ScrollPage(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas=tk.Canvas(self,bg=BG,highlightthickness=0)
        y=ttk.Scrollbar(self,orient='vertical',command=self.canvas.yview)
        x=ttk.Scrollbar(self,orient='horizontal',command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        self.canvas.grid(row=0,column=0,sticky='nsew')
        y.grid(row=0,column=1,sticky='ns');x.grid(row=1,column=0,sticky='ew')
        self.rowconfigure(0,weight=1);self.columnconfigure(0,weight=1)
        self.page=ttk.Frame(self.canvas,padding=(0,0,5,48))
        self.window=self.canvas.create_window((0,0),window=self.page,anchor='nw')
        self._pending=None
        self.page.bind('<Configure>',self.schedule,add='+')
        self.canvas.bind('<Configure>',self.schedule,add='+')
    def schedule(self,event=None):
        if self._pending is None:self._pending=self.after_idle(self.resize)
    def resize(self):
        self._pending=None
        w=max(self.canvas.winfo_width(),self.page.winfo_reqwidth())
        h=max(self.canvas.winfo_height(),self.page.winfo_reqheight())
        self.canvas.itemconfigure(self.window,width=w,height=h)
        self.canvas.configure(scrollregion=(0,0,w,h))
    def scroll(self,event):
        # Let text and table widgets retain their own inner scroll behaviour.
        widget=self.winfo_containing(event.x_root,event.y_root)
        if widget is None:return
        if widget.winfo_class() in ('Text','Treeview','TCombobox','TEntry','Entry'):return
        cur=widget
        while cur is not None and cur!=self:
            cur=getattr(cur,'master',None)
        if cur!=self:return
        delta=getattr(event,'delta',0)
        steps=-int(delta/120) if delta else (-1 if event.num==4 else 1)
        if not steps and delta:steps=-1 if delta>0 else 1
        if event.state & 1:self.canvas.xview_scroll(steps*3,'units')
        else:self.canvas.yview_scroll(steps*3,'units')
        return 'break'

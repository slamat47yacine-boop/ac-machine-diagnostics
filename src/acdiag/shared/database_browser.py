# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Common import, export, search and raw-record UI used by both databases."""
import tkinter as tk
from tkinter import ttk,filedialog,simpledialog
from .ui import table,fill,bar,file_dialog,fig_panel,axis
from ..core.catalog import COLUMNS

class DatabaseBrowser:
    def build_database_browser(self,p,family,analyze,plot):
        self.heading(p,('Synchronous' if family=='synchronous' else 'Asynchronous')+' database','Persistent common schema. Browse references separately from experimental records. Original source values and unknown units are retained.')
        search=tk.StringVar(); scope=tk.StringVar(value=family); row=ttk.Frame(p);row.pack(fill='x');ttk.Label(row,text='Search').pack(side='left',padx=4);ttk.Entry(row,textvariable=search,width=35).pack(side='left')
        ttk.Combobox(row,values=[family,'unknown','All'],textvariable=scope,state='readonly',width=15).pack(side='left',padx=4)
        label=ttk.Label(p,text='');label.pack(anchor='w',pady=4)
        tab=table(p,COLUMNS,[150,95,75,80,105,120,185,50])
        def refresh():
            r=self.catalog.rows(scope.get(),search.get());fill(tab,r);label.config(text=f'{len(r)} parameter records')
        def import_db():
            path=file_dialog('Import Excel or CSV database')
            if path:
                role=simpledialog.askstring('Evidence type','Enter reference, experimental_recording, synthetic, or imported_unverified',initialvalue='imported_unverified')
                if role is None:return
                if role not in ('reference','experimental_recording','synthetic','imported_unverified'):raise ValueError('Unknown evidence role.')
                count=self.catalog.import_file(path,family,role);refresh();self.status.set(f'{count} new parameter rows saved; exact duplicates skipped.')
        def export_db():
            path=filedialog.asksaveasfilename(defaultextension='.csv',filetypes=[('Canonical CSV','*.csv')])
            if path:self.catalog.export(path,scope.get());self.status.set('Unified database export saved.')
        def select_record():
            records=[r for r in self.records if r['family']==family]
            if not records:raise ValueError('No raw recordings in this family.')
            ident=simpledialog.askstring('Recording ID','Available IDs: '+', '.join(x['id'] for x in records),initialvalue=records[0]['id'])
            if ident is None:return None
            rec=next((r for r in records if r['id']==ident),None)
            if not rec:raise ValueError('Unknown recording ID.')
            return rec
        def open_rec():
            rec=select_record()
            if rec is not None:analyze(rec)
        def preview():
            rec=select_record()
            if rec is None:return
            win=tk.Toplevel(self.root);win.title(rec['id']+' raw channels');win.geometry('900x560')
            ttk.Label(win,text=rec['note'],wraplength=850).pack(anchor='w',padx=10)
            f,c=fig_panel(win);a=f.add_subplot(111)
            plot(rec,a);axis(a,'Time (s)','Raw channel scale');c.draw()
        ttk.Button(row,text='Search',command=refresh).pack(side='left',padx=5);bar(p,[('Import sheets',lambda:self.safe(import_db)),('Export CSV',lambda:self.safe(export_db)),('Preview raw reference recording',lambda:self.safe(preview))])
        self._db_refresh[('Synchronous DB' if family=='synchronous' else 'Asynchronous DB')]=refresh
        refresh()


# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Synchronous database and source-aware generator recording analysis."""
from tkinter import simpledialog
import pandas as pd
from .core.catalog import DATA

class SynchronousDatabasePage:
    def synchronous_db_page(self,p):
        self.build_database_browser(p,'synchronous',self.analyze_synchronous_record,self.plot_synchronous_record)

    def analyze_synchronous_record(self,rec):
        frequency=simpledialog.askstring('Frequency','Confirm recording frequency (Hz) from source documentation:',initialvalue='60')
        if frequency is None:return
        self.wave_summary=None;self.wave=None;self.wave_snapshot={};self.machine_metadata={};self.same.set(False)
        for k in self.form:
            if k not in ('threshold','parameter_unit','model_role','rated_power_kind','rated_pf_type','reactive_direction','flux'):self.form[k].set('')
        self.occ=None;self.scc=None
        for k,v in dict(family='Synchronous',mode='Generator',connection='Y',rotor='Unknown',machine_id='UFFS_generator',frequency=frequency,pole_pairs='',origin='Experimental recording',network='Unknown',saturation='Unknown',use_rated_V='No',use_rated_PF='No',test_circuit_model='Circle only').items():self.form[k].set(v)
        self.balanced.set(False)
        self.import_wave(DATA/rec['path'],True)

    def plot_synchronous_record(self,rec,ax):
        d=pd.read_csv(DATA/rec['path'],header=None)
        x=d.iloc[:,0]
        for k in range(1,min(9,d.shape[1])):
            ax.plot(x,d.iloc[:,k],label='Channel '+str(k+1),alpha=.8)

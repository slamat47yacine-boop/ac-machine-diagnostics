# Copyright (c) 2026 slamat47yacine-boop | AC Machine Diagnostics
"""Asynchronous database and experimental motor startup integration."""
from .core.catalog import DATA
from .core.startup_ai import load_raw

class AsynchronousDatabasePage:
    def asynchronous_db_page(self,p):
        self.build_database_browser(p,'asynchronous',self.analyze_asynchronous_record,self.plot_asynchronous_record)

    def analyze_asynchronous_record(self,rec):
        self.go('AI / experiments')
        self.ai_select.set(rec['id'])
        self.plot_startup()

    def plot_asynchronous_record(self,rec,ax):
        t,x=load_raw(DATA/rec['path'])
        ax.plot(t,x,label='Raw current channel')

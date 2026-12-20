import React from 'react';
import {
  LayoutDashboard, UploadCloud, PlayCircle, ShieldAlert, FileCheck, GitBranch,
  GitCompare, BookOpen, Cpu, Layers, Sparkles, Map, History, FileDown,
  User, Lock, Settings, Info, KeyRound, Atom, Gauge, LogOut, Shield, X
} from 'lucide-react';
import { AuthUser } from '../../services/quantumshieldApi';

interface SidebarProps {
  currentTab: string;
  onSelectTab: (tab: string) => void;
  user: AuthUser | null;
  onLogout: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  user,
  onLogout,
  mobileOpen,
  onCloseMobile,
}) => {
  const navGroups = [
    {
      title: 'Assessment Workflow',
      items: [
        { id: 'dashboard', label: 'Main Dashboard', icon: LayoutDashboard },
        { id: 'upload', label: 'PKI Artifact Upload', icon: UploadCloud },
        { id: 'process', label: 'Assessment Processing', icon: PlayCircle },
        { id: 'results', label: 'Assessment Results', icon: ShieldAlert },
        { id: 'cert-details', label: 'Certificate Details', icon: FileCheck },
        { id: 'chain-explorer', label: 'Chain Explorer', icon: GitBranch },
        { id: 'history', label: 'Assessment History', icon: History },
      ],
    },
    {
      title: 'PQC & Migration',
      items: [
        { id: 'comparison', label: 'Algorithm Comparison', icon: GitCompare },
        { id: 'evidence', label: 'Research & Benchmarks', icon: BookOpen },
        { id: 'suitability', label: 'Application Suitability', icon: Cpu },
        { id: 'hybrid', label: 'Hybrid Assessment', icon: Layers },
        { id: 'recommendations', label: 'Migration Recommendations', icon: Sparkles },
        { id: 'roadmap', label: 'Migration Roadmap', icon: Map },
        { id: 'report-center', label: 'Report Center', icon: FileDown },
      ],
    },
    {
      title: 'Live Crypto Lab',
      items: [
        { id: 'classical', label: 'Classical PKI Lab', icon: KeyRound },
        { id: 'pqc', label: 'ML-DSA-44 Lab', icon: Atom },
        { id: 'benchmark', label: 'Live Benchmarking', icon: Gauge },
      ],
    },
    {
      title: 'Account & Governance',
      items: [
        { id: 'profile', label: 'User Profile', icon: User },
        ...(user?.role === 'Administrator' || user?.role === 'Researcher'
          ? [{ id: 'admin', label: 'Admin & ML Studio', icon: Lock }]
          : []),
        { id: 'system-settings', label: 'System Settings', icon: Settings },
        { id: 'about', label: 'About QuantumShield', icon: Info },
      ],
    },
  ];

  const handleSelect = (id: string) => {
    onSelectTab(id);
    onCloseMobile();
  };

  const content = (
    <aside className="w-64 flex-shrink-0 border-r border-slate-800 bg-[#090E1A] flex flex-col justify-between h-screen">
      <div className="flex flex-col min-h-0 flex-1">
        <div className="p-4 border-b border-slate-800/80 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-tr from-cyan-600 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/20">
              <Shield className="h-5 w-5 text-white" />
            </div>
            <div>
              <h1 className="font-bold text-sm tracking-wide text-white flex items-center gap-1.5">
                QuantumShield
                <span className="text-[10px] bg-cyan-500/20 text-cyan-400 font-mono px-1.5 rounded border border-cyan-500/30">v2</span>
              </h1>
              <p className="text-[10px] text-slate-400">PKI & PQC Migration</p>
            </div>
          </div>
          <button onClick={onCloseMobile} className="lg:hidden text-slate-400 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="p-3 space-y-4 overflow-y-auto flex-1">
          {navGroups.map((group) => (
            <div key={group.title}>
              <div className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                {group.title}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = currentTab === item.id;
                  return (
                    <button
                      key={item.id}
                      onClick={() => handleSelect(item.id)}
                      className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                        active
                          ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30'
                          : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/50'
                      }`}
                    >
                      <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-cyan-400' : 'text-slate-500'}`} />
                      <span className="truncate">{item.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>
      </div>

      <div className="p-3 border-t border-slate-800/80 flex items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="text-xs font-medium text-white truncate">{user?.username || 'Guest'}</div>
          <div className="text-[10px] text-cyan-400 truncate">{user?.role}</div>
        </div>
        <button
          onClick={onLogout}
          title="Sign Out"
          className="p-2 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    </aside>
  );

  return (
    <>
      <div className="hidden lg:block sticky top-0 h-screen">{content}</div>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/60" onClick={onCloseMobile} />
          <div className="relative z-10">{content}</div>
        </div>
      )}
    </>
  );
};

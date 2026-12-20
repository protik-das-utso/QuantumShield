import React from 'react';
import { ShieldCheck, Cpu, Menu } from 'lucide-react';
import { SystemInfo } from '../../types';

interface HeaderProps {
  currentTabName: string;
  systemInfo: SystemInfo | null;
  onOpenMobileMenu: () => void;
}

export const Header: React.FC<HeaderProps> = ({ currentTabName, systemInfo, onOpenMobileMenu }) => {
  return (
    <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-slate-800 bg-[#0B1120]/85 px-4 lg:px-8 backdrop-blur-md">
      <div className="flex items-center gap-3">
        <button
          onClick={onOpenMobileMenu}
          className="lg:hidden p-2 rounded-lg text-slate-300 hover:bg-slate-800"
          aria-label="Open menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <h2 className="text-sm sm:text-base font-semibold text-white tracking-tight truncate">{currentTabName}</h2>
        <span className="hidden md:inline-block text-xs font-mono text-cyan-400 bg-cyan-950/60 border border-cyan-800/40 px-2 py-0.5 rounded">
          QuantumShield
        </span>
      </div>

      <div className="flex items-center gap-3">
        <div className="hidden sm:flex items-center gap-2 rounded-lg border border-emerald-500/20 bg-emerald-500/5 px-3 py-1.5 text-xs text-emerald-400">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <span className="font-medium">FIPS 203 / 204 Ready</span>
        </div>
        {systemInfo && (
          <div className="hidden xl:flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900/60 px-3 py-1.5 text-xs text-slate-300 font-mono">
            <Cpu className="h-3.5 w-3.5 text-cyan-400" />
            <span>{systemInfo.openssl_version}</span>
          </div>
        )}
      </div>
    </header>
  );
};

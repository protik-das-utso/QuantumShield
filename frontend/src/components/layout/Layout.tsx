import React, { useState } from 'react';
import { Sidebar } from './Sidebar';
import { Header } from './Header';
import { SystemInfo } from '../../types';
import { AuthUser } from '../../services/quantumshieldApi';

interface LayoutProps {
  currentTab: string;
  onSelectTab: (tab: string) => void;
  systemInfo: SystemInfo | null;
  user: AuthUser | null;
  onLogout: () => void;
  children: React.ReactNode;
}

const TAB_NAMES: Record<string, string> = {
  dashboard: 'Main Security Dashboard',
  upload: 'PKI Artifact Upload & Parser',
  process: 'Assessment Processing',
  results: 'Assessment Results & Findings',
  'cert-details': 'X.509 Certificate Details',
  'chain-explorer': 'Certificate Chain Explorer',
  history: 'Assessment History',
  comparison: 'Algorithm Comparison (Signatures vs KEM)',
  evidence: 'PQC Research & Benchmark Library',
  suitability: 'Application Suitability Assessment',
  hybrid: 'Hybrid Cryptography Assessment',
  recommendations: 'Migration Recommendations & ML Predictor',
  roadmap: '6-Phase PQC Migration Roadmap',
  'report-center': 'PDF Report Center',
  classical: 'Classical PKI Live Lab',
  pqc: 'ML-DSA-44 Live Lab',
  benchmark: 'Live Cryptographic Benchmarking',
  profile: 'User Profile',
  admin: 'Admin Dashboard & ML Studio',
  'system-settings': 'System Settings',
  about: 'About QuantumShield',
};

export const Layout: React.FC<LayoutProps> = ({
  currentTab,
  onSelectTab,
  systemInfo,
  user,
  onLogout,
  children,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[#060B14]">
      <Sidebar
        currentTab={currentTab}
        onSelectTab={onSelectTab}
        user={user}
        onLogout={onLogout}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />
      <div className="flex-1 flex flex-col min-w-0">
        <Header
          currentTabName={TAB_NAMES[currentTab] || 'QuantumShield'}
          systemInfo={systemInfo}
          onOpenMobileMenu={() => setMobileOpen(true)}
        />
        <main className="flex-1 p-4 sm:p-6 lg:p-8 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
};

import { Bell, BookOpen, Braces, FileText, FlaskConical, Gauge, Globe, History, KeyRound, Plus, Radio, ScanLine, Settings, ShieldCheck } from 'lucide-react';

/** The pages of the signed-in area. The first five are in the bar at the top. */
export const MAIN_PAGES = [
  { href: '/dashboard', title: 'Dashboard', note: 'Page', icon: Gauge },
  { href: '/scans', title: 'Scans', note: 'Page', icon: ScanLine },
  { href: '/rules', title: 'Rules', note: 'Page', icon: Braces },
  { href: '/reports', title: 'Reports', note: 'Page', icon: FileText },
  { href: '/settings', title: 'Settings', note: 'Page', icon: Settings },
];
export const MORE_PAGES = [
  { href: '/threats/feed', title: 'Threat feed', note: 'Page', icon: Radio, about: 'Serious findings and known attacks' },
  { href: '/threats/map', title: 'Threat map', note: 'Page', icon: Globe, about: 'Countries found in your files' },
  { href: '/research', title: 'Research', note: 'Page', icon: FlaskConical, about: 'Datasets, experiments and results' },
];
export const ALL_PAGES = [
  { href: '/scans/new', title: 'New scan', note: 'Page', icon: Plus },
  ...MAIN_PAGES,
  ...MORE_PAGES,
  { href: '/settings/security', title: 'Security', note: 'Settings', icon: ShieldCheck },
  { href: '/settings/notifications', title: 'Notifications', note: 'Settings', icon: Bell },
  { href: '/settings/api-keys', title: 'API keys', note: 'Settings', icon: KeyRound },
  { href: '/settings/activity', title: 'Activity', note: 'Settings', icon: History },
  { href: '/documentation', title: 'Documentation', note: 'Page', icon: BookOpen },
];

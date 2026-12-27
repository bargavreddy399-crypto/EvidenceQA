import React, { useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  FileText,
  MessageSquareText,
  ShieldCheck,
  GitCompare,
  BarChart3,
  History,
  User,
  Settings,
  Info,
  LogOut,
  Menu,
  X,
  Sun,
  Moon,
  ChevronLeft,
  ChevronRight,
  Cloud,
  Cpu,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useTheme } from '../context/ThemeContext'
import { useToast } from '../context/ToastContext'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/ask', label: 'Ask Questions', icon: MessageSquareText },
  { to: '/verification', label: 'Evidence Verification', icon: ShieldCheck },
  { to: '/compare', label: 'Retrieval Comparison', icon: GitCompare },
  { to: '/analytics', label: 'Research Analytics', icon: BarChart3 },
  { to: '/history', label: 'Question History', icon: History },
  { to: '/profile', label: 'User Profile', icon: User },
  { to: '/settings', label: 'Settings', icon: Settings },
  { to: '/about', label: 'About Project', icon: Info },
]

export default function Layout() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const { user, settings, logout } = useAuth()
  const { theme, toggleTheme } = useTheme()
  const toast = useToast()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    toast.info('Signed out successfully.')
    navigate('/')
  }

  const [browserAI,setBrowserAI] = useState(false)
  const [askCloud,setAskCloud] = useState(false)
  const { pathname } = useLocation()
  const browserActive = browserAI && ['/ask','/verification'].includes(pathname)
  const isCloudMode = !browserActive && (pathname === '/ask' ? askCloud :
    settings?.operating_mode === 'cloud' && settings?.cloud_ai_consent)

  const SidebarContent = ({ mobile = false }) => (
    <div className="flex h-full flex-col bg-navy-900 text-slate-200 border-r border-navy-800">
      {/* Brand */}
      <div className="flex h-16 items-center justify-between px-4 border-b border-navy-800 shrink-0">
        <Link
          to="/dashboard"
          className="flex items-center gap-2.5 overflow-hidden"
          onClick={() => mobile && setMobileOpen(false)}
        >
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white font-bold shadow-sm">
            EQ
          </div>
          {(!collapsed || mobile) && (
            <div className="leading-tight truncate">
              <div className="text-base font-bold text-white tracking-tight">EvidenceQA</div>
              <div className="text-[10px] text-indigo-300 uppercase tracking-wider font-medium">
                RAG &amp; Verification
              </div>
            </div>
          )}
        </Link>
        {mobile ? (
          <button
            onClick={() => setMobileOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-navy-800 hover:text-white"
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        ) : (
          <button
            onClick={() => setCollapsed((c) => !c)}
            className="hidden lg:flex rounded-lg p-1.5 text-slate-400 hover:bg-navy-800 hover:text-white transition-colors"
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        )}
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => mobile && setMobileOpen(false)}
            title={collapsed && !mobile ? label : undefined}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-navy-800 hover:text-white'
              } ${collapsed && !mobile ? 'justify-center px-2' : ''}`
            }
          >
            <Icon className="h-5 w-5 shrink-0" />
            {(!collapsed || mobile) && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>

      {/* Bottom user info & logout */}
      <div className="border-t border-navy-800 p-3 shrink-0">
        {(!collapsed || mobile) && user && (
          <div className="mb-2.5 rounded-lg bg-navy-950/60 px-3 py-2">
            <div className="truncate text-sm font-semibold text-white">{user.full_name}</div>
            <div className="truncate text-xs text-slate-400">{user.email}</div>
          </div>
        )}
        <button
          onClick={handleLogout}
          title={collapsed && !mobile ? 'Sign out' : undefined}
          className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-300 hover:bg-red-600/20 hover:text-red-300 transition-colors ${
            collapsed && !mobile ? 'justify-center px-2' : ''
          }`}
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {(!collapsed || mobile) && <span>Sign Out</span>}
        </button>
      </div>
    </div>
  )

  return (
    <div className="flex min-h-screen bg-slate-50 dark:bg-navy-950">
      {/* Desktop sidebar */}
      <aside
        className={`hidden lg:block shrink-0 transition-all duration-200 ${
          collapsed ? 'w-[72px]' : 'w-64'
        }`}
      >
        <div className="sticky top-0 h-screen">
          <SidebarContent />
        </div>
      </aside>

      {/* Mobile sidebar drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-10 w-64 max-w-[80vw] h-full">
            <SidebarContent mobile />
          </div>
        </div>
      )}

      {/* Main content area */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white/90 px-4 backdrop-blur-md dark:border-navy-800 dark:bg-navy-900/90 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <span className="font-semibold text-navy-900 dark:text-white">EvidenceQA</span>
              <span>/</span>
              <span>Extractive QA &amp; Hallucination Detection</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <Link
              to="/settings"
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium border transition-colors ${
                isCloudMode
                  ? 'bg-indigo-50 text-indigo-700 border-indigo-200 hover:bg-indigo-100 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800'
                  : 'bg-slate-100 text-slate-700 border-slate-200 hover:bg-slate-200 dark:bg-navy-800 dark:text-slate-300 dark:border-navy-700'
              }`}
              title={browserActive ? 'Browser AI enabled on this page' : 'Configure operating mode in Settings'}
            >
              {isCloudMode ? <Cloud className="h-3.5 w-3.5" /> : <Cpu className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">
                {browserActive ? 'Browser AI' : isCloudMode ? 'Cloud AI Mode' : 'Lightweight Mode'}
              </span>
            </Link>

            <button
              onClick={toggleTheme}
              className="rounded-lg border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-100 dark:border-navy-700 dark:bg-navy-950 dark:text-slate-300 dark:hover:bg-navy-800 transition-colors"
              aria-label="Toggle color theme"
              title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
            >
              {theme === 'dark' ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        {/* Page body */}
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet context={{ browserAI, setBrowserAI, askCloud, setAskCloud }} />
        </main>
      </div>
    </div>
  )
}

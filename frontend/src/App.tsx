import React, { lazy, Suspense, useEffect, useState } from 'react'
import { ToastProvider } from '@/components/ui/Toast'
import { AuthProvider, useAuth } from '@/context/AuthContext'
import { DemoBanner } from '@/components/layout/DemoBanner'
import { Navbar } from '@/components/layout/Navbar'
import { Footer } from '@/components/layout/Footer'
import { AuthModal } from '@/components/auth/AuthModal'
import { DemoRoleSwitcher } from '@/components/auth/DemoRoleSwitcher'
import { LandingPage } from '@/pages/LandingPage'
import { PanelLoading } from '@/components/dashboard/Dashboard'
import { demoModeEnabled } from '@/lib/demoMode'

const CustomerDashboard = lazy(() => import('@/pages/dashboards/CustomerDashboard').then((module) => ({ default: module.CustomerDashboard })))
const OrganizerDashboard = lazy(() => import('@/pages/dashboards/OrganizerDashboard').then((module) => ({ default: module.OrganizerDashboard })))
const SupplierDashboard = lazy(() => import('@/pages/dashboards/SupplierDashboard').then((module) => ({ default: module.SupplierDashboard })))
const AdminDashboard = lazy(() => import('@/pages/dashboards/AdminDashboard').then((module) => ({ default: module.AdminDashboard })))

const AppContent: React.FC = () => {
  const { user } = useAuth()
  const [customerWorkspace, setCustomerWorkspace] = useState<{ userId: string; organizer: boolean }>()
  const [currentView, setCurrentView] = useState<'landing' | 'dashboard'>('landing')
  const [navigation, setNavigation] = useState({ target: '', sequence: 0 })
  const [authModalOpen, setAuthModalOpen] = useState<boolean>(false)
  const [authInitialMode, setAuthInitialMode] = useState<'login' | 'register'>('login')
  const [demoSwitcherOpen, setDemoSwitcherOpen] = useState<boolean>(false)

  const handleOpenAuth = (mode: 'login' | 'register') => {
    setAuthInitialMode(mode)
    setAuthModalOpen(true)
  }

  const handleOpenDemoSwitcher = () => {
    setDemoSwitcherOpen(true)
  }

  const handleNavigate = (target: string) => {
    setCurrentView(target === 'dashboard' ? 'dashboard' : 'landing')
    setNavigation((previous) => ({ target, sequence: previous.sequence + 1 }))
  }

  useEffect(() => {
    if (!navigation.target) return
    const element = document.getElementById(navigation.target)
    if (element) {
      element.focus({ preventScroll: true })
      element.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
    } else {
      window.scrollTo({ top: 0 })
      document.getElementById('main-content')?.focus({ preventScroll: true })
    }
  }, [navigation])

  const openDashboard = () => handleNavigate('dashboard')

  const renderDashboard = () => {
    if (!user) {
      return (
        <LandingPage
          onOpenAuth={handleOpenAuth}
          onOpenDemoSwitcher={handleOpenDemoSwitcher}
          onNavigateToDashboard={openDashboard}
        />
      )
    }

    // Role-based routing
    if (user.role === 'ADMIN') {
      return <AdminDashboard key={user.id} />
    }
    if (user.role === 'SUPPLIER') {
      return <SupplierDashboard key={user.id} />
    }
    const useOrganizerWorkspace = customerWorkspace?.userId === user.id
      ? customerWorkspace.organizer
      : user.email === 'rahul.organizer@bulkshare.com'

    if (useOrganizerWorkspace) {
      return <OrganizerDashboard key={user.id} onOpenHousehold={() => setCustomerWorkspace({ userId: user.id, organizer: false })} />
    }
    return <CustomerDashboard key={user.id} onOpenOrganizer={() => setCustomerWorkspace({ userId: user.id, organizer: true })} />
  }

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main-content" className="sr-only z-50 rounded-xl bg-white px-4 py-3 font-bold text-ink focus:not-sr-only focus:absolute focus:left-4 focus:top-4">Skip to content</a>
      <DemoBanner />
      <Navbar
        onOpenAuth={handleOpenAuth}
        onOpenDemoSwitcher={handleOpenDemoSwitcher}
        currentView={currentView}
        onNavigate={handleNavigate}
      />

      <main id="main-content" tabIndex={-1} className="motion-stage flex-1 outline-none">
        {currentView === 'dashboard' ? (
          <Suspense fallback={<div className="site-container py-10"><PanelLoading label="Loading your dashboard" /></div>}>{renderDashboard()}</Suspense>
        ) : (
          <LandingPage
            onOpenAuth={handleOpenAuth}
            onOpenDemoSwitcher={handleOpenDemoSwitcher}
            onNavigateToDashboard={user ? openDashboard : undefined}
          />
        )}
      </main>

      <Footer onNavigate={handleNavigate} />

      {authModalOpen && (
        <AuthModal
          isOpen
          onClose={() => setAuthModalOpen(false)}
          initialMode={authInitialMode}
          onOpenDemoSwitcher={handleOpenDemoSwitcher}
          onSuccess={openDashboard}
        />
      )}

      {/* Evaluator Demo Role Switcher */}
      {demoModeEnabled && <DemoRoleSwitcher
        isOpen={demoSwitcherOpen}
        onClose={() => setDemoSwitcherOpen(false)}
        onNavigateToDashboard={openDashboard}
      />}
    </div>
  )
}

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <ToastProvider><AppContent /></ToastProvider>
    </AuthProvider>
  )
}

export default App

import { useLayoutEffect, useRef } from 'react'
import gsap from 'gsap'
import AppLink from './AppLink.jsx'
import BrandMark from './BrandMark.jsx'
import Icon from './Icon.jsx'

const links = [
  { path: '/', label: 'Home', icon: 'home' },
  { path: '/analyze', label: 'New analysis', icon: 'scan' },
  { path: '/overview', label: 'Overview', icon: 'grid' },
  { path: '/findings', label: 'Detailed findings', icon: 'shield' },
  { path: '/report', label: 'Reports', icon: 'file' },
  { path: '/history', label: 'Analysis history', icon: 'clock' },
  { path: '/compare', label: 'Compare', icon: 'compare' },
]

export default function Sidebar({ currentPath, onNavigate }) {
  const navRef = useRef(null)
  const indicatorRef = useRef(null)
  const priorPath = useRef(null)

  useLayoutEffect(() => {
    const nav = navRef.current
    const indicator = indicatorRef.current
    const activeLink = nav?.querySelector('[aria-current="page"]')
    if (!nav || !indicator || !activeLink) return undefined

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const moveIndicator = (animate = true) => {
      const top = activeLink.offsetTop + 8
      const height = Math.max(12, activeLink.offsetHeight - 16)
      if (!animate || reducedMotion || priorPath.current === null) {
        gsap.set(indicator, { top, height })
      } else {
        gsap.to(indicator, { top, height, duration: 0.42, ease: 'power3.inOut', overwrite: true })
      }
    }

    moveIndicator()
    priorPath.current = currentPath
    window.addEventListener('resize', moveIndicator)
    return () => {
      window.removeEventListener('resize', moveIndicator)
      gsap.killTweensOf(indicator)
    }
  }, [currentPath])

  return (
    <aside className="app-sidebar flex w-full shrink-0 flex-col border-b border-[#e8e5de] px-5 py-4 md:fixed md:inset-y-0 md:left-0 md:z-40 md:h-screen md:w-[252px] md:overflow-y-auto md:border-b-0 md:border-r md:border-white/10 md:px-6 md:py-7">
      <AppLink to="/" onNavigate={onNavigate} aria-label="InstallJail home" className="mx-auto flex w-fit items-center focus-visible:outline-[#536B54]">
        <BrandMark className="brand-mark max-w-[188px]" />
      </AppLink>
      <div className="sidebar-section-label mt-7 hidden text-[9px] font-bold uppercase tracking-[0.2em] md:block">Workspace</div>
      <nav ref={navRef} className="relative mt-4 flex gap-1.5 overflow-x-auto pb-1 md:flex-col md:overflow-visible" aria-label="Main navigation">
        <span ref={indicatorRef} aria-hidden="true" className="sidebar-active-indicator pointer-events-none absolute left-0 top-0 hidden w-[3px] rounded-sm bg-[var(--ij-forest)] md:block" />
        {links.map((link) => {
          const active = currentPath === link.path
          return (
            <AppLink
              key={link.path}
              to={link.path}
              onNavigate={onNavigate}
              aria-current={active ? 'page' : undefined}
              className={`sidebar-link flex shrink-0 items-center gap-3 rounded-md px-3.5 py-2.5 text-[13px] transition-colors ${active ? 'font-bold' : 'font-semibold'}`}
            >
              <Icon name={link.icon} className="h-[17px] w-[17px]" />
              {link.label}
            </AppLink>
          )
        })}
      </nav>
      <div className="sidebar-status mt-5 hidden rounded-lg border p-3.5 md:mt-auto md:block">
        <div className="sidebar-status-title flex items-center gap-2 text-xs font-bold"><span className="h-1.5 w-1.5 rounded-full bg-[#536B54]" /> MVP server not connected</div>
        <p className="sidebar-status-copy mt-2 text-[11px] leading-5">Analysis pages are ready for the team API contract.</p>
      </div>
    </aside>
  )
}

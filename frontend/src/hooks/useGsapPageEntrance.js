import { useLayoutEffect } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

gsap.registerPlugin(ScrollTrigger)

const reduceMotionQuery = '(prefers-reduced-motion: reduce)'

function animatePanelDetails(panel) {
  panel.querySelectorAll('[data-gsap-counter]').forEach((node) => {
    const target = Number(node.textContent.trim())
    if (!Number.isFinite(target)) return
    const counter = { value: 0 }
    node.textContent = '0'
    gsap.to(counter, {
      value: target,
      duration: 0.95,
      ease: 'power2.out',
      snap: { value: 1 },
      onUpdate: () => { node.textContent = String(counter.value) },
    })
  })

  panel.querySelectorAll('[data-gsap-risk-ring]').forEach((ring) => {
    const finalDash = ring.getAttribute('stroke-dasharray')
    if (!finalDash) return
    const circumference = 2 * Math.PI * Number(ring.getAttribute('r') || 48)
    gsap.fromTo(ring, { strokeDasharray: `0 ${circumference}` }, { strokeDasharray: finalDash, duration: 1.15, ease: 'power2.out' })
  })

  panel.querySelectorAll('[data-gsap-chart-bar]').forEach((bar, index) => {
    gsap.fromTo(bar, { scaleX: 0, transformOrigin: 'left center' }, { scaleX: 1, duration: 0.7, delay: index * 0.08, ease: 'power3.out', clearProps: 'transform' })
  })
}

export default function useGsapPageEntrance(rootRef, pageKey) {
  useLayoutEffect(() => {
    const root = rootRef.current
    const media = window.matchMedia(reduceMotionQuery)
    if (!root || media.matches) return undefined

    const context = gsap.context(() => {
      const intro = gsap.utils.toArray('.page-heading, .home-hero, .analysis-hero, .result-masthead', root)
      gsap.fromTo(intro,
        { autoAlpha: 0, y: 26 },
        { autoAlpha: 1, y: 0, duration: 0.68, stagger: 0.09, ease: 'power3.out', clearProps: 'opacity,visibility,transform' },
      )

      const homeHero = root.querySelector('.home-hero')
      if (homeHero) {
        const words = gsap.utils.toArray('[data-gsap-word]', homeHero)
        const supporting = homeHero.querySelector('[data-gsap-supporting]')
        const cta = homeHero.querySelector('[data-gsap-cta]')
        const brand = homeHero.querySelector('.home-brand-panel')
        const heroTimeline = gsap.timeline({ delay: 0.08 })
        heroTimeline.fromTo(words,
          { autoAlpha: 0, y: 38, rotateX: -12 },
          { autoAlpha: 1, y: 0, rotateX: 0, duration: 0.7, stagger: 0.045, ease: 'power4.out', clearProps: 'opacity,visibility,transform' },
        )
        if (supporting) heroTimeline.fromTo(supporting, { autoAlpha: 0, y: 16 }, { autoAlpha: 1, y: 0, duration: 0.5, ease: 'power3.out', clearProps: 'opacity,visibility,transform' }, '-=0.32')
        if (cta) heroTimeline.fromTo(cta, { autoAlpha: 0, y: 14, scale: 0.98 }, { autoAlpha: 1, y: 0, scale: 1, duration: 0.5, ease: 'back.out(1.25)', clearProps: 'opacity,visibility,transform' }, '-=0.24')
        if (brand) heroTimeline.fromTo(brand, { autoAlpha: 0, x: 22, scale: 0.97 }, { autoAlpha: 1, x: 0, scale: 1, duration: 0.68, ease: 'power3.out', clearProps: 'opacity,visibility,transform' }, 0.2)
        const atmosphere = homeHero.querySelector('[data-gsap-atmosphere]')
        if (atmosphere) gsap.to(atmosphere, { x: -18, y: 14, scale: 1.1, duration: 7, repeat: -1, yoyo: true, ease: 'sine.inOut' })
      }

      const panels = gsap.utils.toArray('.premium-panel, .result-masthead', root)
      if (panels.length) {
        ScrollTrigger.batch(panels, {
          start: 'top 88%',
          once: true,
          onEnter: (elements) => gsap.fromTo(elements,
            { autoAlpha: 0, y: 42, scale: 0.975 },
            {
              autoAlpha: 1,
              y: 0,
              scale: 1,
              duration: 0.72,
              stagger: 0.12,
              ease: 'power3.out',
              clearProps: 'opacity,visibility,transform',
              onComplete: () => elements.forEach(animatePanelDetails),
            },
          ),
        })
      }

      ScrollTrigger.refresh()
    }, root)

    const handleMotionPreference = (event) => {
      if (event.matches) context.revert()
    }
    media.addEventListener?.('change', handleMotionPreference)
    return () => {
      media.removeEventListener?.('change', handleMotionPreference)
      context.revert()
    }
  }, [rootRef, pageKey])
}

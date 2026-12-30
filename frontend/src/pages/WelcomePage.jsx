import AppLink from '../components/AppLink.jsx'
import BrandMark from '../components/BrandMark.jsx'
import Icon from '../components/Icon.jsx'
import PageHeading from '../components/PageHeading.jsx'
import Panel from '../components/Panel.jsx'

const capabilities = [
  { icon: 'box', title: 'Dependency review', copy: 'Understand package and dependency health from a structured analysis report.' },
  { icon: 'shield', title: 'Security signals', copy: 'Review vulnerability and suspicious-script findings with clear status context.' },
  { icon: 'file', title: 'Actionable reports', copy: 'Bring findings and recommended next steps together in one readable report.' },
]

export default function WelcomePage({ onNavigate }) {
  return (
    <>
      <section data-gsap-reveal className="home-hero relative overflow-hidden rounded-[18px] border border-[#405a48] px-6 py-9 shadow-[0_24px_50px_rgba(41,59,48,0.12)] sm:px-10 sm:py-12 lg:px-14 lg:py-14">
        <span data-gsap-atmosphere aria-hidden="true" className="hero-atmosphere pointer-events-none absolute -right-16 -top-20 h-72 w-72 rounded-full bg-[#A6B79F]/10 blur-3xl" />
        <div className="relative z-[1] grid items-center gap-9 lg:grid-cols-[minmax(0,1fr)_320px] lg:gap-14">
          <div className="max-w-2xl">
            <div className="mb-7 inline-flex rounded-md border border-white/15 bg-white/5 p-2.5 sm:hidden"><BrandMark className="max-w-[150px]" /></div>
            <p className="text-[9px] font-bold uppercase tracking-[0.23em] text-[#C8D4C4]">InstallJail · package security workspace</p>
            <h1 aria-label="Know what comes with your dependencies." className="mt-4 text-[38px] leading-[1.08] text-[#FAF8F2] sm:text-[48px] lg:text-[56px]">{'Know what comes with your dependencies.'.split(' ').map((word, index) => <span data-gsap-word key={`${word}-${index}`} className="mr-[0.18em] inline-block last:mr-0">{word}</span>)}</h1>
            <p data-gsap-supporting className="mt-5 max-w-xl text-[14px] leading-7 text-[#D7DED5] sm:text-[15px]">Review npm dependency vulnerabilities and suspicious install-script signals in one focused workspace, with clear context for what to do next.</p>
            <div data-gsap-cta className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
              <AppLink to="/analyze" onNavigate={onNavigate} className="primary-action inline-flex h-12 items-center justify-center gap-2 rounded-md px-5 text-sm font-bold">Start package review <Icon name="arrow" className="h-4 w-4" /></AppLink>
              <span className="text-[11px] font-medium text-[#C2CDC1]">Frontend preview · analysis service not connected</span>
            </div>
          </div>
          <div className="home-brand-panel relative z-[1] justify-self-stretch rounded-[14px] border p-5 sm:p-6">
            <BrandMark className="mx-auto max-w-[230px]" />
            <div className="mt-6 border-t border-[#d9ddd4] pt-4">
              <p className="text-[9px] font-bold uppercase tracking-[0.18em] text-[#71866D]">Review workflow</p>
              <ol className="mt-3 space-y-2.5">
                {[['01', 'Package manifest'], ['02', 'Security checks'], ['03', 'Findings & guidance']].map(([number, label]) => <li key={number} className="flex items-center gap-3 text-xs font-semibold text-[#354B3D]"><span className="font-mono text-[10px] text-[#71866D]">{number}</span>{label}</li>)}
              </ol>
              <p className="mt-3 text-[10px] leading-4 text-[#68746a]">Workflow illustration only. No package is analyzed on this page.</p>
            </div>
          </div>
        </div>
      </section>

      <section className="mt-10" aria-labelledby="capabilities-title">
        <PageHeading eyebrow="Built for a clearer review" title="Security context, organized." description="A structured workspace for package metadata, security signals and next steps. The interface is not connected to the MVP server yet." />
        <div className="grid gap-3 md:grid-cols-3">
          {capabilities.map((item) => (
            <Panel key={item.title} data-gsap-reveal className="capability-panel !p-5 sm:!p-6">
              <div className="grid h-10 w-10 place-items-center rounded-md bg-[#E9EDE5] text-[#354B3D]"><Icon name={item.icon} className="h-[19px] w-[19px]" /></div>
              <h2 className="mt-5 text-[15px] font-bold tracking-tight text-[#26382E]">{item.title}</h2>
              <p className="mt-2 text-[13px] leading-6 text-[#626d64]">{item.copy}</p>
            </Panel>
          ))}
        </div>
      </section>
    </>
  )
}

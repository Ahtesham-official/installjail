export default function PageHeading({ eyebrow, title, description, action }) {
  return (
    <div data-gsap-reveal className="page-heading mb-8 flex flex-col justify-between gap-4 border-b border-[#e3e2d9] pb-5 sm:flex-row sm:items-end sm:gap-8">
      <div>
        {eyebrow && <p className="text-[9px] font-bold uppercase tracking-[0.2em] text-[#71866D]">{eyebrow}</p>}
        <h1 className="mt-1.5 text-[29px] font-extrabold leading-tight tracking-tight text-[#26382E] sm:text-[34px]">{title}</h1>
        {description && <p className="mt-2 max-w-2xl text-[13px] leading-6 text-[#626d64]">{description}</p>}
      </div>
      {action}
    </div>
  )
}

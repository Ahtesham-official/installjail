export default function BrandMark({ className = '' }) {
  return (
    <img
      src="/assets/installjail-logo.png"
      alt="InstallJail — Secure your dependencies."
      className={`block h-auto w-full max-w-[184px] object-contain ${className}`}
    />
  )
}

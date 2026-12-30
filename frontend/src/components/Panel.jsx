export default function Panel({ children, className = '', ...props }) {
  return <section {...props} className={`premium-panel rounded-[14px] border border-[#e4e3da] bg-[#FFFDF9] p-5 sm:p-6 ${className}`}>{children}</section>
}

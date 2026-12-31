export default function AppLink({ to, onNavigate, className = '', children, onClick, ...props }) {
  function handleClick(event) {
    onClick?.(event)
    if (
      event.defaultPrevented ||
      event.button !== 0 ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey
    ) return

    event.preventDefault()
    onNavigate(to)
  }

  return <a href={to} onClick={handleClick} className={className} {...props}>{children}</a>
}

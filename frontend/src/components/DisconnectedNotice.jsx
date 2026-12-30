import Icon from './Icon.jsx'

export default function DisconnectedNotice({ title = 'Analysis service not connected', children }) {
  return (
    <div className="analysis-status-panel flex items-start gap-3 rounded-lg border border-[#dce1d6] bg-[#f1eee6] p-4 text-[13px] text-[#46594A]" role="status">
      <Icon name="alert" className="mt-0.5 h-4 w-4 shrink-0 text-[#71866D]" />
      <div><p className="font-semibold text-[#354B3D]">{title}</p><p className="mt-1 leading-5 text-[#5e6c60]">{children}</p></div>
    </div>
  )
}

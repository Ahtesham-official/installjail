import { useState } from 'react'
import Icon from '../Icon.jsx'
import { formatFileSize } from '../../utils/packageInputValidation.js'

export default function FileSelection({ files, onFilesSelected, onRemoveFile, disabled = false, fileError }) {
  const [isDragging, setIsDragging] = useState(false)
  return (
    <div>
      <p className="block text-xs font-medium text-[#59615b]">Package files <span className="font-normal text-[#929791]">(optional)</span></p>
      <label
        htmlFor="package-files"
        onDragOver={(event) => { event.preventDefault(); if (!disabled) setIsDragging(true) }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setIsDragging(false)
          if (!disabled) onFilesSelected(Array.from(event.dataTransfer.files || []))
        }}
        className={`upload-zone mt-2 flex min-h-40 flex-col items-center justify-center rounded-lg border border-dashed px-5 py-6 text-center ${isDragging ? 'ring-4 ring-[#dce6d7]' : ''} ${disabled ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'}`}
      >
        <span className="grid h-11 w-11 place-items-center rounded-md bg-[#354B3D] text-[#F8F6F1] shadow-sm"><Icon name="upload" className="h-5 w-5" /></span>
        <span className="mt-3 text-sm font-bold text-[#354B3D]">Choose package files</span>
        <span className="mt-1 text-xs text-[#5f6c60]">package.json, package-lock.json, ZIP, TGZ or TAR.GZ</span>
        <span className="mt-3 rounded-full border border-[#d8dfd3] bg-white/70 px-2.5 py-1 text-[9px] font-semibold uppercase tracking-[0.12em] text-[#64745f]">Select files from this device</span>
        <input
          id="package-files"
          type="file"
          accept=".json,.zip,.tgz,.tar.gz,application/json,application/zip,application/gzip"
          multiple
          disabled={disabled}
          className="sr-only"
          onChange={(event) => {
            onFilesSelected(Array.from(event.target.files || []))
            event.target.value = ''
          }}
        />
      </label>
      <p className="mt-2 text-[10px] leading-5 text-[#68746a]">Files are selected locally for this UI preview. They are not uploaded, opened or executed.</p>
      {fileError && <p className="mt-2 text-xs font-medium text-[#965f50]" role="alert">{fileError}</p>}
      {files.length > 0 && (
        <ul className="mt-3 space-y-2" aria-label="Selected package files">
          {files.map((file) => (
            <li key={`${file.name}-${file.size}-${file.lastModified}`} className="flex items-center gap-3 rounded-md border border-[#e1e3da] bg-[#f8f7f2] px-3 py-3">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-md bg-[#EAE5F0] text-[#5d536e]"><Icon name="file" className="h-4 w-4" /></span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-xs font-medium text-[#4c554e]">{file.name}</span>
                <span className="mt-0.5 block text-[11px] text-[#929791]">{formatFileSize(file.size)}</span>
              </span>
              <button type="button" disabled={disabled} onClick={() => onRemoveFile(file)} aria-label={`Remove ${file.name}`} className="rounded-md px-2 py-1 text-xs font-medium text-[#7c7169] hover:bg-[#F2E5DF] hover:text-[#765344] disabled:opacity-50">Remove</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

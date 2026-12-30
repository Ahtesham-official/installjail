const packageNamePattern = /^(?:@[a-z0-9][a-z0-9._~-]*\/)?[a-z0-9][a-z0-9._~-]*$/
const versionPattern = /^v?(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/
const archiveExtensions = ['.zip', '.tgz', '.tar.gz']
const supportedManifestNames = ['package.json', 'package-lock.json']

export function isSupportedPackageFile(file) {
  const name = file.name.toLowerCase()
  return supportedManifestNames.includes(name) || archiveExtensions.some((extension) => name.endsWith(extension))
}

export function formatFileSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function validatePackageInput({ packageName, packageVersion, files }) {
  const errors = {}
  const normalizedName = packageName.trim()
  const normalizedVersion = packageVersion.trim()
  const hasManifest = files.some((file) => file.name.toLowerCase() === 'package.json')
  const hasLockfile = files.some((file) => file.name.toLowerCase() === 'package-lock.json')
  const hasArchive = files.some((file) => archiveExtensions.some((extension) => file.name.toLowerCase().endsWith(extension)))
  const hasPackageFile = hasManifest || hasLockfile || hasArchive

  if (normalizedName && (!packageNamePattern.test(normalizedName) || normalizedName.length > 214)) {
    errors.packageName = 'Enter a valid npm package name, such as express or @scope/package.'
  }

  if (normalizedName && !normalizedVersion && !hasPackageFile) {
    errors.packageVersion = 'Enter a version, such as 4.18.2.'
  } else if (normalizedVersion && !versionPattern.test(normalizedVersion)) {
    errors.packageVersion = 'Use a full version such as 1.2.3, optionally with a prerelease.'
  }

  if (!normalizedName && !hasPackageFile) {
    errors.packageSource = 'Enter a package name and version, choose package.json, or select a supported archive.'
  }

  return { valid: Object.keys(errors).length === 0, errors }
}

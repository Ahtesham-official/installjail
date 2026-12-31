const packageNamePattern = /^(?:@[a-z0-9~-][a-z0-9._~-]*\/)?[a-z0-9~-][a-z0-9._~-]*$/
const versionPattern = /^(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$/
const archiveExtensions = ['.whl', '.zip', '.tgz', '.tar.gz']
const supportedManifestNames = ['package.json']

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
  if (files.length) {
    if (normalizedName || normalizedVersion) errors.packageSource = 'Choose a file or enter an npm package, one source at a time.'
    else if (files.length !== 1 || !isSupportedPackageFile(files[0])) errors.packageSource = 'Choose one supported file.'
  } else {
    if (!normalizedName || !packageNamePattern.test(normalizedName) || normalizedName.length > 214 ||
        ['node_modules', 'favicon.ico'].includes(normalizedName)) {
      errors.packageName = 'Enter an npm name such as express or @scope/package, or choose a file.'
    }
    const isTag = /^[a-z][a-z0-9_-]*$/.test(normalizedVersion) && !['x', 'v'].includes(normalizedVersion)
    if (normalizedVersion.length > 128 || (normalizedVersion && !isTag && !versionPattern.test(normalizedVersion))) {
      errors.packageVersion = 'Use an exact version such as 1.2.3 or a tag such as latest.'
    }
  }
  return { valid: Object.keys(errors).length === 0, errors }
}

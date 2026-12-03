import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { CircleAlert, X } from 'lucide-react'
import { useAuth } from './auth'

type DeviceType = 'router' | 'switch' | 'server'

type DeviceFormProps = {
  onClose: () => void
  onCreated: (name: string) => void
}

function isIPv4(value: string) {
  const parts = value.split('.')
  return parts.length === 4 && parts.every((part) => /^(0|[1-9]\d{0,2})$/.test(part) && Number(part) <= 255)
}

function DeviceForm({ onClose, onCreated }: DeviceFormProps) {
  const { request } = useAuth()
  const dialogRef = useRef<HTMLDialogElement>(null)
  const requestRef = useRef<AbortController | null>(null)
  const [deviceId, setDeviceId] = useState('')
  const [name, setName] = useState('')
  const [deviceType, setDeviceType] = useState<DeviceType>('router')
  const [ipAddress, setIpAddress] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [message, setMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    const dialog = dialogRef.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  useEffect(() => () => requestRef.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors: Record<string, string> = {}
    if (!deviceId.trim()) nextErrors.deviceId = 'Enter a device ID.'
    if (!name.trim()) nextErrors.name = 'Enter a device name.'
    if (!isIPv4(ipAddress.trim())) nextErrors.ipAddress = 'Enter a valid IPv4 address.'
    setErrors(nextErrors)
    setMessage('')
    if (Object.keys(nextErrors).length) return

    setSubmitting(true)
    const controller = new AbortController()
    requestRef.current = controller
    try {
      const response = await request('/devices', {
        method: 'POST',
        signal: controller.signal,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          device_id: deviceId.trim(), name: name.trim(), device_type: deviceType,
          ip_address: ipAddress.trim(), status: 'online',
        }),
      })
      if (response.status === 403) {
        setMessage('You do not have permission to add devices.')
      } else if (response.status === 409) {
        setMessage('A device with this ID already exists.')
      } else if (response.status === 422) {
        setMessage('Please check the device details and try again.')
      } else if (!response.ok) {
        setMessage('Unable to add the device. Please try again.')
      } else {
        onCreated(name.trim())
      }
    } catch {
      if (!controller.signal.aborted) setMessage('Unable to connect to the API. Please try again.')
    } finally {
      if (!controller.signal.aborted) setSubmitting(false)
    }
  }

  return (
    <dialog ref={dialogRef} className="device-dialog" onClose={onClose} onCancel={(event) => { if (submitting) event.preventDefault() }} aria-labelledby="form-title">
      <div className="dialog-header"><div><h2 id="form-title">Add device</h2><p>Register a device in your network inventory.</p></div><button type="button" className="icon-button" aria-label="Close" title="Close" disabled={submitting} onClick={() => dialogRef.current?.close()}><X size={18} /></button></div>
      <form onSubmit={submit} noValidate>
        {message && <div className="form-alert" role="alert"><CircleAlert size={16} />{message}</div>}
        <div className="form-field"><label htmlFor="device-id">Device ID <span>*</span></label><input id="device-id" value={deviceId} onChange={(event) => setDeviceId(event.target.value)} placeholder="e.g. RTR-106" autoFocus aria-invalid={Boolean(errors.deviceId)} aria-describedby={errors.deviceId ? 'device-id-error' : undefined} />{errors.deviceId && <small id="device-id-error">{errors.deviceId}</small>}</div>
        <div className="form-field"><label htmlFor="device-name">Device name <span>*</span></label><input id="device-name" value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Chennai-Edge-Router" aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? 'device-name-error' : undefined} />{errors.name && <small id="device-name-error">{errors.name}</small>}</div>
        <div className="form-field"><label htmlFor="device-type">Device type <span>*</span></label><select id="device-type" value={deviceType} onChange={(event) => setDeviceType(event.target.value as DeviceType)}><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></div>
        <div className="form-field"><label htmlFor="ip-address">IP address <span>*</span></label><input id="ip-address" value={ipAddress} onChange={(event) => setIpAddress(event.target.value)} placeholder="e.g. 192.168.80.10" inputMode="decimal" aria-invalid={Boolean(errors.ipAddress)} aria-describedby={errors.ipAddress ? 'ip-address-error' : undefined} />{errors.ipAddress && <small id="ip-address-error">{errors.ipAddress}</small>}</div>
        <div className="dialog-actions"><button type="button" className="secondary-button" disabled={submitting} onClick={() => dialogRef.current?.close()}>Cancel</button><button type="submit" className="primary-button" disabled={submitting}>{submitting ? 'Adding...' : 'Add device'}</button></div>
      </form>
    </dialog>
  )
}

export default DeviceForm
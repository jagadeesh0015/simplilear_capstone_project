import { useEffect, useState } from 'react'
import { AlertCircle, Bell, ChartNoAxesCombined, Clock3 } from 'lucide-react'
import { useAuth } from './auth'
import './Analytics.css'

type TypeCount = { device_type: string; online_count: number; offline_count: number }
type AlertCount = { device_id: string; name: string; alert_count: number }
type LatestAlert = { alert_id: number; device_id: string; device_name: string; message: string; timestamp: string }
type DeviceAnalytics = {
  total_devices: number
  online_count: number
  offline_count: number
  by_type: TypeCount[]
  total_alerts: number
  alerts_by_device: AlertCount[]
  repeated_alert_devices: AlertCount[]
  latest_alerts: LatestAlert[]
}

function Analytics() {
  const { request } = useAuth()
  const [data, setData] = useState<DeviceAnalytics | null>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [errorMessage, setErrorMessage] = useState('Unable to load analytics.')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    async function loadAnalytics() {
      try {
        const response = await request('/analytics/devices', { signal: controller.signal })
        if (response.status === 403) throw new Error('You do not have permission to view analytics.')
        if (!response.ok) throw new Error('Unable to load analytics')
        const result: DeviceAnalytics = await response.json()
        if (controller.signal.aborted) return
        setData(result)
        setState('ready')
      } catch (error) {
        if (!controller.signal.aborted) {
          setErrorMessage(error instanceof Error && error.message.startsWith('You do not') ? error.message : 'Unable to load analytics.')
          setState('error')
        }
      }
    }
    void loadAnalytics()
    return () => controller.abort()
  }, [attempt, request])

  if (state === 'loading') return <div className="analytics-message" role="status">Loading analytics...</div>
  if (state === 'error' || !data) return <div className="analytics-message analytics-error" role="alert"><AlertCircle size={18} />{errorMessage} <button type="button" onClick={() => { setState('loading'); setAttempt((value) => value + 1) }}>Try again</button></div>

  return (
    <div className="analytics">
      <section aria-labelledby="device-analytics-title">
        <div className="analytics-heading"><div><span className="analytics-kicker">FLEET HEALTH</span><h2 id="device-analytics-title">Device analytics</h2><p>Device status by type</p></div><ChartNoAxesCombined size={19} aria-hidden="true" /></div>
        <div className="distribution-panel">
          <div className="distribution-legend"><span><i className="legend-dot online" /> Online</span><span><i className="legend-dot offline" /> Offline</span></div>
          {data.by_type.map((item) => {
            const total = item.online_count + item.offline_count
            const onlineWidth = total ? (item.online_count / total) * 100 : 0
            const offlineWidth = total ? (item.offline_count / total) * 100 : 0
            return <div className="distribution-row" key={item.device_type}><div className="distribution-label"><strong>{item.device_type}</strong><span>{total} {total === 1 ? 'device' : 'devices'}</span></div><div className="bar-track" role="img" aria-label={`${item.device_type}: ${item.online_count} online, ${item.offline_count} offline`}><span className="bar-online" style={{ width: `${onlineWidth}%` }} /><span className="bar-offline" style={{ width: `${offlineWidth}%` }} /></div><div className="distribution-counts"><span>{item.online_count} online</span><span>{item.offline_count} offline</span></div></div>
          })}
        </div>
      </section>

      <section aria-labelledby="alert-analytics-title" className="alert-section">
        <div className="analytics-heading"><div><span className="analytics-kicker">ALERT ACTIVITY</span><h2 id="alert-analytics-title">Alert analytics</h2><p>Recorded alerts across your fleet</p></div><Bell size={19} aria-hidden="true" /></div>
        <div className="alert-metrics"><div><span>Total alerts</span><strong>{data.total_alerts}</strong></div><div><span>Devices with repeated alerts</span><strong>{data.repeated_alert_devices.length}</strong></div></div>
        <div className="analytics-columns">
          <div className="analytics-group"><h3>Repeated alerts</h3>{data.repeated_alert_devices.length === 0 ? <p className="analytics-empty">No devices with repeated alerts.</p> : <div className="repeated-scroll"><table className="repeated-table"><thead><tr><th scope="col">DEVICE</th><th scope="col">DEVICE ID</th><th scope="col">ALERTS</th></tr></thead><tbody>{data.repeated_alert_devices.map((device) => <tr key={device.device_id}><td>{device.name}</td><td className="mono">{device.device_id}</td><td>{device.alert_count}</td></tr>)}</tbody></table></div>}</div>
          <div className="analytics-group"><h3>Latest alerts</h3>{data.latest_alerts.length === 0 ? <p className="analytics-empty">No alerts recorded.</p> : <div className="latest-list">{data.latest_alerts.map((alert) => <article className="latest-alert" key={alert.alert_id}><span className="latest-icon"><AlertCircle size={16} /></span><div><strong>{alert.device_name}</strong><span className="latest-id">{alert.device_id}</span><p>{alert.message}</p><time dateTime={alert.timestamp}><Clock3 size={12} />{new Date(alert.timestamp).toLocaleString()}</time></div></article>)}</div>}</div>
        </div>
      </section>
    </div>
  )
}

export default Analytics
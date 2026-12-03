import { useEffect, useRef, useState } from 'react'
import {
  Activity, ArrowDownRight, ArrowUpRight, CircleAlert, CircleCheck,
  Database, LayoutGrid, LogOut, Network, Plus, RefreshCw, Router, Search, Server, Wifi, X,
} from 'lucide-react'
import DeviceForm from './DeviceForm'
import Analytics from './Analytics'
import LoginPage from './LoginPage'
import { useAuth } from './auth'
import './App.css'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

type LoadState = 'loading' | 'ready' | 'error'

function DeviceIcon({ type }: { type: Device['device_type'] }) {
  if (type === 'server') return <Server size={17} />
  if (type === 'switch') return <Network size={17} />
  return <Router size={17} />
}

function Dashboard() {
  const { session, request, logout } = useAuth()
  const isAdmin = session?.user.role === 'admin'
  const [devices, setDevices] = useState<Device[]>([])
  const [filteredDevices, setFilteredDevices] = useState<Device[]>([])
  const [state, setState] = useState<LoadState>('loading')
  const [filterState, setFilterState] = useState<LoadState>('loading')
  const [revision, setRevision] = useState(0)
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [updating, setUpdating] = useState<string | null>(null)
  const [statusError, setStatusError] = useState('')
  const [inventoryError, setInventoryError] = useState('Unable to load devices')
  const updateRef = useRef<AbortController | null>(null)

  useEffect(() => () => updateRef.current?.abort(), [])

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      try {
        const response = await request('/devices', { signal: controller.signal })
        if (response.status === 403) throw new Error('You do not have permission to view devices')
        if (!response.ok) throw new Error('Unable to load devices')
        const data: unknown = await response.json()
        if (!Array.isArray(data)) throw new Error('Unexpected response')
        if (controller.signal.aborted) return
        setDevices(data as Device[])
        setUpdatedAt(new Date())
        setState('ready')
      } catch (error) {
        if (!controller.signal.aborted) {
          setInventoryError(error instanceof Error && error.message.startsWith('You do not') ? error.message : 'Unable to load devices')
          setState('error')
        }
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [revision, request])

  useEffect(() => {
    const controller = new AbortController()
    const parameters = new URLSearchParams()
    if (search.trim()) parameters.set('search', search.trim())
    if (statusFilter) parameters.set('status', statusFilter)
    if (typeFilter) parameters.set('device_type', typeFilter)

    async function loadFilteredDevices() {
      try {
        const query = parameters.toString()
        const response = await request(`/devices${query ? `?${query}` : ''}`, { signal: controller.signal })
        if (response.status === 403) throw new Error('You do not have permission to view devices')
        if (!response.ok) throw new Error('Unable to load devices')
        const data: unknown = await response.json()
        if (!Array.isArray(data)) throw new Error('Unexpected response')
        if (controller.signal.aborted) return
        setFilteredDevices(data as Device[])
        setFilterState('ready')
      } catch (error) {
        if (!controller.signal.aborted) {
          setInventoryError(error instanceof Error && error.message.startsWith('You do not') ? error.message : 'Unable to load devices')
          setFilterState('error')
        }
      }
    }

    void loadFilteredDevices()
    return () => controller.abort()
  }, [revision, search, statusFilter, typeFilter, request])

  const online = devices.filter((device) => device.status === 'online').length
  const offline = devices.filter((device) => device.status === 'offline').length
  const hasFilters = Boolean(search.trim() || statusFilter || typeFilter)

  function refresh() {
    setState('loading')
    setFilterState('loading')
    setRevision((value) => value + 1)
  }

  function clearFilters() {
    if (!search && !statusFilter && !typeFilter) return
    setFilterState('loading')
    setSearch('')
    setStatusFilter('')
    setTypeFilter('')
  }

  async function changeStatus(device: Device, status: Device['status']) {
    setStatusError('')
    setUpdating(device.device_id)
    const controller = new AbortController()
    updateRef.current = controller
    try {
      const response = await request(`/devices/${encodeURIComponent(device.device_id)}/status`, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }), signal: controller.signal,
      })
      if (response.status === 403) setStatusError('You do not have permission to update devices.')
      else if (response.status === 422) setStatusError('The selected status is invalid.')
      else if (!response.ok) setStatusError('Unable to update the device status.')
      else refresh()
    } catch {
      if (!controller.signal.aborted) setStatusError('Unable to connect to the API. Please try again.')
    } finally {
      if (!controller.signal.aborted) setUpdating(null)
    }
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark"><Activity size={21} strokeWidth={2.2} /></span><span>NetPulse<span className="brand-dot">.</span></span></div>
        <div className="sidebar-section">WORKSPACE</div>
        <a className="nav-item active" href="#inventory" aria-current="page"><LayoutGrid size={18} /> Overview</a>
        <div className="sidebar-bottom"><span className="workspace-icon"><Network size={17} /></span><span><strong>Network operations</strong><small>Device workspace</small></span></div>
      </aside>

      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumb"><strong className="compact-brand">NetPulse</strong><span>Workspace</span><span className="breadcrumb-separator">/</span><strong>Overview</strong></div>
          <div className="session-controls"><div className={`connection ${state === 'ready' ? 'connected' : ''}`}><span className="connection-dot" />{state === 'ready' ? 'API connected' : state === 'loading' ? 'Connecting' : 'API unavailable'}</div><span className="session-user">{session?.user.username} <span>{session?.user.role}</span></span><button type="button" className="logout-button" onClick={logout} title="Log out" aria-label="Log out"><LogOut size={17} /></button></div>
        </header>

        <main className="content" id="inventory">
          <div className="page-heading">
            <div><div className="eyebrow"><span /> NETWORK OVERVIEW</div><h1>Device inventory</h1><p>A view of your registered network devices.</p></div>
            <div className="heading-actions"><button type="button" className="refresh-button" onClick={refresh} disabled={state === 'loading'} title="Refresh inventory"><RefreshCw size={16} className={state === 'loading' ? 'spinning' : ''} /> Refresh</button>{isAdmin && <button type="button" className="primary-button" onClick={() => setShowForm(true)}><Plus size={16} /> Add device</button>}</div>
          </div>

          {notice && <div className="success-notice" role="status"><CircleCheck size={17} /><span>{notice}</span><button type="button" className="icon-button" aria-label="Dismiss message" title="Dismiss" onClick={() => setNotice('')}><X size={16} /></button></div>}
          {statusError && <div className="form-alert" role="alert"><CircleAlert size={16} />{statusError}</div>}

          <div className="section-label"><span>FLEET SNAPSHOT</span><span>{updatedAt ? `Updated ${updatedAt.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}` : 'Awaiting data'}</span></div>
          <section className="metrics" aria-label="Device summary">
            <article className="metric"><div className="metric-heading"><span>Total devices</span><span className="metric-icon total"><Database size={18} /></span></div><div className="metric-number">{state === 'ready' ? devices.length : '--'}</div><div className="metric-caption"><span className="caption-dot neutral" /> Registered inventory</div></article>
            <article className="metric"><div className="metric-heading"><span>Online devices</span><span className="metric-icon online"><ArrowUpRight size={19} /></span></div><div className="metric-number">{state === 'ready' ? online : '--'}</div><div className="metric-caption"><span className="caption-dot green" /> Marked online</div></article>
            <article className="metric"><div className="metric-heading"><span>Offline devices</span><span className="metric-icon offline"><ArrowDownRight size={19} /></span></div><div className="metric-number">{state === 'ready' ? offline : '--'}</div><div className="metric-caption"><span className="caption-dot orange" /> Marked offline</div></article>
          </section>

          <section className="inventory-section" aria-labelledby="inventory-title">
            <div className="inventory-heading"><div><div className="inventory-title-line"><h2 id="inventory-title">All devices</h2>{filterState === 'ready' && <span className="count-badge">{filteredDevices.length}</span>}</div><p>Registered devices across your network</p></div><div className="inventory-icon"><Wifi size={18} /></div></div>
            <div className="inventory-filters">
              <div className="search-control"><Search size={16} aria-hidden="true" /><label className="visually-hidden" htmlFor="device-search">Search devices</label><input id="device-search" type="search" placeholder="Search devices by name" value={search} onChange={(event) => { setFilterState('loading'); setSearch(event.target.value) }} /></div>
              <label className="visually-hidden" htmlFor="status-filter">Filter by status</label><select id="status-filter" value={statusFilter} onChange={(event) => { setFilterState('loading'); setStatusFilter(event.target.value) }}><option value="">All statuses</option><option value="online">Online</option><option value="offline">Offline</option></select>
              <label className="visually-hidden" htmlFor="type-filter">Filter by device type</label><select id="type-filter" value={typeFilter} onChange={(event) => { setFilterState('loading'); setTypeFilter(event.target.value) }}><option value="">All device types</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select>
              <button type="button" className="clear-filters" onClick={clearFilters} disabled={!hasFilters}>Clear filters</button>
            </div>
            {(state === 'loading' || filterState === 'loading') && <div className="state-message" role="status">Loading devices...</div>}
            {state !== 'loading' && filterState !== 'loading' && (state === 'error' || filterState === 'error') && <div className="state-message error" role="alert"><CircleAlert size={20} /><strong>{inventoryError}</strong><span>Check your access and try again.</span><button type="button" onClick={refresh}>Try again</button></div>}
            {state === 'ready' && filterState === 'ready' && filteredDevices.length === 0 && <div className="state-message"><Network size={22} /><strong>No devices found</strong><span>{hasFilters ? 'No devices match your filters.' : 'Your inventory is empty.'}</span>{hasFilters && <button type="button" onClick={clearFilters}>Clear filters</button>}</div>}
            {state === 'ready' && filterState === 'ready' && filteredDevices.length > 0 && <div className="table-scroll"><table><thead><tr><th scope="col">DEVICE</th><th scope="col">TYPE</th><th scope="col">IP ADDRESS</th><th scope="col">DEVICE ID</th><th scope="col">STATUS</th></tr></thead><tbody>{filteredDevices.map((device) => <tr key={device.device_id}><td><div className="device-name"><span className={`device-icon ${device.device_type}`}><DeviceIcon type={device.device_type} /></span><span>{device.name}</span></div></td><td className="type-cell">{device.device_type}</td><td className="mono">{device.ip_address}</td><td className="mono device-id">{device.device_id}</td><td>{isAdmin ? <select className={`status-select ${device.status}`} aria-label={`Change status for ${device.name} (${device.device_id})`} value={device.status} disabled={updating !== null} onChange={(event) => void changeStatus(device, event.target.value as Device['status'])}><option value="online">Online</option><option value="offline">Offline</option></select> : <span className={`status-badge ${device.status}`}>{device.status === 'online' ? <CircleCheck size={13} /> : <CircleAlert size={13} />}{device.status}</span>}</td></tr>)}</tbody></table></div>}
            {state === 'ready' && filterState === 'ready' && filteredDevices.length > 0 && <div className="table-footer">Showing {filteredDevices.length} of {devices.length} devices <span>NetPulse inventory</span></div>}
          </section>
          <Analytics key={revision} />
          <footer className="page-footer"><span>NETPULSE <span className="footer-separator">/</span> NETWORK OPERATIONS</span><span>Inventory overview</span></footer>
        </main>
      </div>
      {showForm && isAdmin && <DeviceForm onClose={() => setShowForm(false)} onCreated={(name) => { setShowForm(false); setNotice(`${name} was added successfully.`); refresh() }} />}
    </div>
  )
}

function App() {
  const { session } = useAuth()
  return session ? <Dashboard key={session.token} /> : <LoginPage />
}

export default App
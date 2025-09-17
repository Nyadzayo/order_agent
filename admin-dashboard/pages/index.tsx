import React, { useState, useEffect } from 'react'

// Simple date formatter
const formatDate = (dateString: string) => {
  const date = new Date(dateString)
  return date.toLocaleDateString() + ' ' + date.toLocaleTimeString()
}

const formatTime = () => {
  return new Date().toLocaleTimeString()
}

interface Order {
  id: string
  order_display_id: string
  customer_name: string
  phone?: string
  status: string
  items_text: string
  locker_name: string
  locker_address: string
  total_amount: number
  payment_reference?: string
  payment_verified: boolean
  waybill_number?: string
  formatted_order_form?: string
  created_at: string
  updated_at: string
}

interface Product {
  sku: string
  name: string
  price: number
  aliases: string[]
}

interface DashboardStats {
  orders_by_status: {
    pending: number
    paid: number
    packed: number
    delivered: number
  }
  total_orders: number
  total_revenue: number
}

export default function Orders() {
  const [orders, setOrders] = useState<Order[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  
  useEffect(() => {
    fetchData()
    // Set up polling for real-time updates
    const interval = setInterval(fetchData, 30000) // Poll every 30 seconds
    return () => clearInterval(interval)
  }, [])
  
  const fetchData = async () => {
    try {
      setError(null)
      
      // Fetch orders, products, and stats in parallel
      const [ordersRes, productsRes, statsRes] = await Promise.all([
        fetch('/api/admin/orders'),
        fetch('/api/admin/products'),
        fetch('/api/admin/dashboard/stats')
      ])
      
      if (!ordersRes.ok || !productsRes.ok || !statsRes.ok) {
        throw new Error('Failed to fetch data')
      }
      
      const [ordersData, productsData, statsData] = await Promise.all([
        ordersRes.json(),
        productsRes.json(),
        statsRes.json()
      ])
      
      setOrders(ordersData)
      setProducts(productsData)
      setStats(statsData)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error occurred')
    } finally {
      setLoading(false)
    }
  }
  
  const verifyPayment = async (orderId: string, paymentRef: string) => {
    try {
      const response = await fetch(`/api/admin/orders/${orderId}/verify-payment`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ payment_reference: paymentRef })
      })
      
      if (!response.ok) {
        throw new Error('Failed to verify payment')
      }
      
      await fetchData() // Refresh data
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to verify payment')
    }
  }
  
  const addWaybill = async (orderId: string, waybillNumber: string) => {
    try {
      const response = await fetch(`/api/admin/orders/${orderId}/waybill`, {
        method: 'POST', 
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ waybill_number: waybillNumber })
      })
      
      if (!response.ok) {
        throw new Error('Failed to add waybill')
      }
      
      await fetchData() // Refresh data
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to add waybill')
    }
  }
  
  const markDelivered = async (orderId: string) => {
    try {
      const response = await fetch(`/api/admin/orders/${orderId}/mark-delivered`, {
        method: 'POST'
      })
      
      if (!response.ok) {
        throw new Error('Failed to mark as delivered')
      }
      
      await fetchData() // Refresh data
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Failed to mark as delivered')
    }
  }
  
  const getStatusColor = (status: string) => {
    switch (status) {
      case 'pending': return 'bg-yellow-100 text-yellow-800'
      case 'paid': return 'bg-green-100 text-green-800'
      case 'packed': return 'bg-blue-100 text-blue-800'
      case 'delivered': return 'bg-purple-100 text-purple-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }
  
  if (loading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto"></div>
          <p className="mt-4 text-gray-600">Loading orders...</p>
        </div>
      </div>
    )
  }
  
  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-center">
          <p className="text-red-600 mb-4">Error: {error}</p>
          <button 
            onClick={fetchData}
            className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }
  
    return (
      <div className="min-h-screen bg-gray-50">
        <div className="max-w-7xl mx-auto py-6 px-4 sm:px-6 lg:px-8">
          {/* Header */}
          <div className="mb-8">
            <h1 className="text-3xl font-bold text-gray-900">Order Management Dashboard</h1>
            <p className="mt-2 text-gray-600">Manage customer orders from Telegram chatbot</p>
          </div>
          
          {/* Stats Cards */}
          {stats && (
            <div className="grid grid-cols-1 md:grid-cols-5 gap-6 mb-8">
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-sm font-medium text-gray-500">Total Orders</h3>
                <p className="text-3xl font-bold text-gray-900">{stats.total_orders}</p>
              </div>
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-sm font-medium text-gray-500">Pending</h3>
                <p className="text-3xl font-bold text-yellow-600">{stats.orders_by_status.pending}</p>
              </div>
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-sm font-medium text-gray-500">Paid</h3>
                <p className="text-3xl font-bold text-green-600">{stats.orders_by_status.paid}</p>
              </div>
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-sm font-medium text-gray-500">Packed</h3>
                <p className="text-3xl font-bold text-blue-600">{stats.orders_by_status.packed}</p>
              </div>
              <div className="bg-white p-6 rounded-lg shadow">
                <h3 className="text-sm font-medium text-gray-500">Revenue</h3>
                <p className="text-3xl font-bold text-green-600">R{stats.total_revenue.toFixed(2)}</p>
              </div>
            </div>
          )}
          
          {/* Product Reference */}
          <div className="mb-8 p-6 bg-blue-50 rounded-lg">
            <h2 className="text-lg font-semibold mb-4 text-blue-900">Available Stock Reference:</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4 text-sm">
              {products.map(product => (
                <div key={product.sku} className="bg-white p-3 rounded border">
                  <div className="font-medium text-gray-900">{product.name}</div>
                  <div className="text-green-600 font-bold">R{product.price}</div>
                  {product.aliases.length > 0 && (
                    <div className="text-xs text-gray-500 mt-1">
                      Also: {product.aliases.slice(0, 2).join(', ')}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
          
          {/* Orders List */}
          <div className="space-y-6">
            {orders.length === 0 ? (
              <div className="text-center py-12 bg-white rounded-lg shadow">
                <p className="text-gray-500 text-lg">No orders yet.</p>
                <p className="text-gray-400">Orders will appear here when customers place them via Telegram.</p>
              </div>
            ) : (
              orders.map(order => (
                <div key={order.id} className="bg-white border-2 border-gray-200 rounded-lg shadow-sm overflow-hidden">
                  {/* Order Form Display */}
                  {order.formatted_order_form && (
                    <div className="bg-gray-50 p-6 border-b">
                      <pre className="font-mono text-sm whitespace-pre-line text-gray-800">
                        {order.formatted_order_form}
                      </pre>
                    </div>
                  )}
                  
                  {/* Action Bar */}
                  <div className="p-6">
                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                      {/* Status and Meta Info */}
                      <div className="flex flex-col sm:flex-row sm:items-center gap-4">
                        <span className={`inline-flex px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(order.status)}`}>
                          {order.status.toUpperCase()}
                        </span>
                        
                        <div className="text-sm text-gray-500 space-y-1 sm:space-y-0 sm:space-x-4 sm:flex">
                          <span>Created: {formatDate(order.created_at)}</span>
                          {order.phone && <span>Phone: {order.phone}</span>}
                          <span>Amount: R{order.total_amount.toFixed(2)}</span>
                        </div>
                      </div>
                      
                      {/* Action Buttons */}
                      <div className="flex flex-wrap gap-3">
                        {order.status === 'pending' && (
                          <button 
                            onClick={() => {
                              // Use existing payment reference as default if available
                              const defaultRef = order.payment_reference || '';
                              const ref = prompt('Enter bank payment reference:', defaultRef);
                              if (ref?.trim()) {
                                verifyPayment(order.id, ref.trim())
                              }
                            }}
                            className="bg-green-600 hover:bg-green-700 text-white px-4 py-2 rounded font-medium transition-colors"
                          >
                            ✓ Verify Payment
                          </button>
                        )}
                        
                        {order.status === 'paid' && !order.waybill_number && (
                          <button
                            onClick={() => {
                              const waybill = prompt('Enter Pudo waybill number:')
                              if (waybill?.trim()) {
                                addWaybill(order.id, waybill.trim())
                              }
                            }}
                            className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded font-medium transition-colors"
                          >
                            📦 Add Waybill
                          </button>
                        )}
                        
                        {order.waybill_number && order.status === 'packed' && (
                          <button
                            onClick={() => {
                              if (confirm('Mark this order as delivered?')) {
                                markDelivered(order.id)
                              }
                            }}
                            className="bg-purple-600 hover:bg-purple-700 text-white px-4 py-2 rounded font-medium transition-colors"
                          >
                            ✅ Mark Delivered
                          </button>
                        )}
                        
                        {/* Status Info */}
                        {order.payment_reference && (
                          <div className="text-sm bg-gray-100 px-3 py-2 rounded">
                            <span className="font-medium">Payment Ref:</span> {order.payment_reference}
                          </div>
                        )}
                        
                        {order.waybill_number && (
                          <div className="text-sm bg-gray-100 px-3 py-2 rounded">
                            <span className="font-medium">Waybill:</span> {order.waybill_number}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
          
          {/* Auto-refresh indicator */}
          <div className="mt-8 text-center text-sm text-gray-500">
            Auto-refreshing every 30 seconds • Last updated: {formatTime()}
          </div>
        </div>
      </div>
    )
}
import request from '@/utils/request'


export function getCustomers(params) {
  return request({
    url: '/api/v1/customers/',
    method: 'get',
    params
  })
}

export function searchCustomers(keyword) {
  return request({
    url: '/api/v1/customers/customers/search',
    method: 'get',
    params: { keyword }
  })
}

export function createCustomer(data) {
  return request({
    url: '/api/v1/customers',
    method: 'post',
    data
  })
}

export function updateCustomer(id, data) {
  return request({
    url: `/api/v1/customers/${id}`,
    method: 'put',
    data
  })
}

export function getCustomerLeads(id) {
  return request({
    url: `/api/v1/customers/${id}/leads`,
    method: 'get'
  })
}
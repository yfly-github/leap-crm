<template>
  <div class="h-full flex flex-col bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">

    <div class="p-4 border-b border-gray-100 shrink-0 bg-white">
      <div class="flex items-center justify-between mb-4">
        <div class="flex items-center gap-3">
          <h2 class="text-xl font-bold text-gray-800 flex items-center">
            <div class="w-1.5 h-5 bg-gradient-to-b from-indigo-400 to-indigo-600 rounded-full mr-2"></div>
            客户档案资产库
          </h2>
          <el-tag type="info" round class="bg-slate-100 border-none text-slate-500 font-medium px-3">共 {{ total }} 个客户主体</el-tag>
        </div>

        <el-button type="primary" class="bg-indigo-600 hover:bg-indigo-700 border-none shadow-md shadow-indigo-500/20" @click="openCreateCustomer">
          <el-icon class="mr-1"><Plus /></el-icon>直接建立客户档案
        </el-button>
      </div>

      <div class="bg-slate-50 border border-slate-100 rounded-xl p-3 flex items-center gap-3 shadow-inner">
        <el-input v-model="searchQuery" placeholder="检索姓名、唯一电话或企业全称..." class="w-80" @keyup.enter="loadData" clearable @clear="loadData">
          <template #prefix><el-icon class="text-gray-400"><Search /></el-icon></template>
        </el-input>
        <el-button type="primary" class="bg-indigo-600 hover:bg-indigo-700 border-none px-5" @click="loadData">
          <el-icon class="mr-1"><Search /></el-icon>数据检索
        </el-button>
      </div>
    </div>

    <div class="flex-1 p-4 overflow-hidden bg-white">
      <el-table :data="tableData" v-loading="loading" height="100%" class="custom-table" :header-cell-style="{ background: '#f8fafc', color: '#475569', fontWeight: '600' }">
        <el-table-column type="index" width="60" align="center" label="序号" />

        <el-table-column prop="name" label="客户姓名" min-width="140">
          <template #default="{ row }">
            <div class="flex items-center cursor-pointer group" @click="openCustomerDetail(row)">
              <el-avatar :size="28" class="bg-indigo-100 text-indigo-600 font-bold mr-2">{{ row.name.charAt(0) }}</el-avatar>
              <span class="font-semibold text-gray-800 group-hover:text-indigo-600 transition-colors underline decoration-dotted underline-offset-4">{{ row.name }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="phone" label="联系电话" min-width="140">
          <template #default="{ row }">
            <span class="font-mono text-gray-700 font-medium">{{ row.phone }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="companyName" label="企业名称" min-width="200">
          <template #default="{ row }">
            <span class="text-gray-700 font-medium">{{ row.companyName || '--' }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="city" label="所在城市" min-width="120">
          <template #default="{ row }">
            <el-tag v-if="row.city" size="small" type="info" effect="plain" class="border-slate-200 text-slate-600 bg-slate-50">{{ row.city }}</el-tag>
            <span v-else class="text-gray-400">--</span>
          </template>
        </el-table-column>

        <el-table-column prop="createdAt" label="建档时间" min-width="180">
          <template #default="{ row }">
            <span class="text-gray-500 text-sm">{{ row.createdAt ? row.createdAt.substring(0, 19) : '--' }}</span>
          </template>
        </el-table-column>

        <el-table-column label="多维关联" width="140" fixed="right" align="center">
          <template #default="{ row }">
            <el-button link type="primary" class="text-indigo-600 hover:text-indigo-800 font-semibold" @click="jumpToCustomerOpportunities(row)">
              <el-icon class="mr-1"><Aim /></el-icon>查看商机
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="p-4 border-t border-gray-100 flex justify-end bg-slate-50 shrink-0">
      <el-pagination v-model:current-page="currentPage" v-model:page-size="pageSize" :total="total" :page-sizes="[10, 20, 50]" background layout="total, sizes, prev, pager, next" @size-change="loadData" @current-change="loadData" />
    </div>

    <el-drawer v-model="drawerVisible" :title="isEditing ? '编辑档案基本面' : '客户 360° 全景视图'" size="680px" destroy-on-close>
      <div v-if="activeCustomer" class="h-full">
        <el-tabs v-model="activeTab" class="customer-tabs">

          <el-tab-pane label="档案静态属性" name="profile">
            <div class="bg-slate-50 p-5 rounded-xl border border-slate-200 mt-2">
              <div class="flex justify-between items-center mb-4 border-b pb-2 border-slate-200">
                <h4 class="text-sm font-bold text-gray-700 flex items-center"><el-icon class="mr-1"><User /></el-icon>基本面信息</h4>
                <el-button v-if="!isEditing" type="primary" size="small" plain @click="startEdit"><el-icon class="mr-1"><Edit /></el-icon>修改资料</el-button>
                <div v-else class="space-x-2">
                  <el-button type="success" size="small" :loading="saveLoading" @click="saveCustomerInfo">保存更改</el-button>
                  <el-button size="small" @click="isEditing = false">取消</el-button>
                </div>
              </div>

              <div v-if="!isEditing" class="grid grid-cols-2 gap-y-3 text-sm">
                <div><span class="text-gray-400">客户姓名：</span><span class="text-gray-800 font-semibold">{{ activeCustomer.name }}</span></div>
                <div><span class="text-gray-400">联系电话：</span><span class="text-gray-800 font-mono font-medium">{{ activeCustomer.phone }}</span></div>
                <div class="col-span-2"><span class="text-gray-400">企业名：</span><span class="text-gray-800">{{ activeCustomer.companyName || '暂无登记' }}</span></div>
                <div><span class="text-gray-400">入库城市：</span><span class="text-gray-800">{{ activeCustomer.city || '暂无登记' }}</span></div>
                <div><span class="text-gray-400">建档时间：</span><span class="text-gray-800 text-xs font-mono">{{ activeCustomer.createdAt || '--' }}</span></div>
              </div>

              <el-form v-else :model="editForm" label-position="top" size="default" class="grid grid-cols-2 gap-x-3 gap-y-1">
                <el-form-item label="客户姓名"><el-input v-model="editForm.name" /></el-form-item>
                <el-form-item label="联系电话"><el-input v-model="editForm.phone" disabled placeholder="主键标识无法修改" /></el-form-item>
                <el-form-item label="企业名称" class="col-span-2"><el-input v-model="editForm.companyName" /></el-form-item>

                <el-form-item label="所在城市">
                  <el-autocomplete
                    v-model="editForm.city"
                    class="w-full"
                    :fetch-suggestions="fetchCitySuggestions"
                    placeholder="例如：上海"
                    clearable
                    @blur="() => editForm.city = normalizeCityInput(editForm.city)"
                  />
                </el-form-item>
              </el-form>
            </div>
          </el-tab-pane>

          <el-tab-pane :label="`派生商机池 (${associatedLeads.length})`" name="leads">
            <div class="bg-white p-1 mt-2">
              <div class="flex justify-between items-center mb-2 border-b pb-2 border-gray-100">
                <h4 class="text-sm font-bold text-gray-700 flex items-center">
                  <div class="w-1 h-3.5 bg-orange-500 rounded-full mr-1.5"></div>
                  历史与跟进中商机
                </h4>
                <el-button type="warning" size="small" plain @click="goToGlobalLeads">去全局商机看板</el-button>
              </div>

              <el-table :data="associatedLeads" v-loading="leadsLoading" size="small" border class="mt-3" :header-cell-style="{ background: '#fafafa' }">
                <el-table-column prop="project" label="商机意向项目" min-width="160" show-overflow-tooltip />
                <el-table-column prop="status" label="跟进阶段" width="100" align="center">
                  <template #default="{ row }">
                    <el-tag :type="getStatusType(row.status)" size="small" effect="light">{{ row.status }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="level" label="意向评级" width="80" align="center">
                  <template #default="{ row }">
                    <span class="font-bold text-orange-600">{{ row.level || 'C' }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="lastFollowUp" label="最后联系时间" width="140" show-overflow-tooltip />
              </el-table>
            </div>
          </el-tab-pane>
        </el-tabs>
      </div>
    </el-drawer>

    <el-dialog v-model="createDialogVisible" title="直接建立客户档案 (纯静态建档)" width="460px" destroy-on-close class="rounded-xl">
      <el-form :model="createForm" :rules="createRules" ref="createFormRef" label-position="top">
        <el-form-item label="客户姓名" prop="name"><el-input v-model="createForm.name" placeholder="请输入客户真实姓名" /></el-form-item>
        <el-form-item label="联系电话" prop="phone"><el-input v-model="createForm.phone" placeholder="请输入11位真实手机号" /></el-form-item>
        <el-form-item label="企业名称"><el-input v-model="createForm.companyName" placeholder="请输入公司全称（选填）" /></el-form-item>

        <el-form-item label="所在城市">
          <el-autocomplete
            v-model="createForm.city"
            class="w-full"
            :fetch-suggestions="fetchCitySuggestions"
            placeholder="例如：上海（选填）"
            clearable
            @blur="() => createForm.city = normalizeCityInput(createForm.city)"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="flex justify-end gap-2">
          <el-button @click="createDialogVisible = false">取消</el-button>
          <el-button type="primary" class="bg-indigo-600 hover:bg-indigo-700 border-none" :loading="createLoading" @click="submitCreateCustomer">确认建档</el-button>
        </div>
      </template>
    </el-dialog>

  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Search, Aim, Plus, Edit, User } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getCustomers, createCustomer, updateCustomer, getCustomerLeads } from '@/api/customers'
import { normalizeCityInput, queryCitySuggestions } from '@/utils/chinaCity'

const router = useRouter()
const tableData = ref([])
const loading = ref(false)
const searchQuery = ref('')
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)

const drawerVisible = ref(false)
const activeTab = ref('profile') // 💡 新增：控制 Drawer 内的 Tab 页签状态
const activeCustomer = ref(null)
const isEditing = ref(false)
const saveLoading = ref(false)
const editForm = reactive({ name: '', companyName: '', city: '' })

const associatedLeads = ref([])
const leadsLoading = ref(false)

const createDialogVisible = ref(false)
const createLoading = ref(false)
const createFormRef = ref(null)
const createForm = reactive({ name: '', phone: '', companyName: '', city: '' })
const createRules = {
  name: [{ required: true, message: '请输入客户姓名', trigger: 'blur' }],
  phone: [{ required: true, message: '请输入联系电话', trigger: 'blur' }, { pattern: /^1[3-9]\d{9}$/, message: '手机号格式不正确', trigger: 'blur' }]
}

const fetchCitySuggestions = (queryString, callback) => callback(queryCitySuggestions(queryString))

const loadData = async () => {
  loading.value = true
  try {
    const res = await getCustomers({ page: currentPage.value, page_size: pageSize.value, keyword: searchQuery.value || undefined })
    const resData = res.data || res
    tableData.value = resData.list || []
    total.value = resData.total || 0
  } catch (error) {
    ElMessage.error('获取客户列表数据失败')
  } finally { loading.value = false }
}

// 💡 独立出的获取关联商机的方法
const loadAssociatedLeads = async (customerId) => {
  leadsLoading.value = true
  try {
    const res = await getCustomerLeads(customerId)
    const resData = res.data || res
    associatedLeads.value = Array.isArray(resData) ? resData : (resData.list || [])
  } catch (e) {
    associatedLeads.value = []
  } finally { leadsLoading.value = false }
}

// 💡 改造1：点击姓名时，打开 Drawer 并聚焦在“档案静态属性” Tab
const openCustomerDetail = async (row) => {
  activeCustomer.value = row
  isEditing.value = false
  activeTab.value = 'profile'
  drawerVisible.value = true
  await loadAssociatedLeads(row.id)
}

// 💡 改造2：点击“查看商机”时，不再跳转路由，而是打开 Drawer 并聚焦在“商机” Tab
const jumpToCustomerOpportunities = async (row) => {
  activeCustomer.value = row
  isEditing.value = false
  activeTab.value = 'leads' // 直接切到商机页签
  drawerVisible.value = true
  await loadAssociatedLeads(row.id)
}

// （可选保留）如果用户真的想跳去商机模块大盘查看，可以点这个按钮
const goToGlobalLeads = () => {
  if (!activeCustomer.value?.phone) return
  router.push({ path: '/leads', query: { keyword: activeCustomer.value.phone } })
}

const startEdit = () => {
  editForm.name = activeCustomer.value.name
  editForm.phone = activeCustomer.value.phone
  editForm.companyName = activeCustomer.value.companyName
  editForm.city = activeCustomer.value.city
  isEditing.value = true
}

const saveCustomerInfo = async () => {
  saveLoading.value = true
  try {
    await updateCustomer(activeCustomer.value.id, editForm)
    ElMessage.success('客户资料全局同步更新成功！')
    Object.assign(activeCustomer.value, editForm)
    isEditing.value = false
    loadData()
  } catch (e) {
    ElMessage.error('更新失败')
  } finally { saveLoading.value = false }
}

const openCreateCustomer = () => {
  createForm.name = ''; createForm.phone = ''; createForm.companyName = ''; createForm.city = ''
  createDialogVisible.value = true
}

const submitCreateCustomer = async () => {
  if (!createFormRef.value) return
  await createFormRef.value.validate(async (valid) => {
    if (valid) {
      createLoading.value = true
      try {
        await createCustomer(createForm)
        ElMessage.success('客户档案独立建立成功！')
        createDialogVisible.value = false
        loadData()
      } catch (e) {
        ElMessage.error(e.response?.data?.message || '建档失败')
      } finally { createLoading.value = false }
    }
  })
}

const getStatusType = (status) => {
  const map = { 'pending': 'info', 'communicating': 'primary', 'deep_following': 'primary', 'invited': 'warning', 'visited': 'warning', 'deposit_paid': 'success', 'signed': 'success', 'lost': 'danger' }
  return map[status] || 'info'
}

onMounted(() => { loadData() })
</script>

<style scoped>
.custom-table { --el-table-header-bg-color: #f8fafc; }
.custom-table :deep(.el-table__inner-wrapper::before) { display: none; }

/* 优化 Tabs 的边距，使其在 Drawer 里更好看 */
:deep(.customer-tabs .el-tabs__header) {
  margin-bottom: 5px;
  padding: 0 10px;
}
</style>
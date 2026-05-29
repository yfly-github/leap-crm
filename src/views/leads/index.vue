<template>
  <div class="h-full flex flex-col bg-slate-50/50 rounded-xl shadow-sm border border-gray-100 overflow-hidden">

    <div class="p-4 border-b border-gray-100 shrink-0 bg-white">
      <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-4">
        <div class="flex items-center gap-3 shrink-0">
          <h2 class="text-xl font-bold text-gray-800 flex items-center whitespace-nowrap leading-none tracking-tight">
            <div class="w-1.5 h-5 bg-gradient-to-b from-orange-400 to-red-500 rounded-full mr-2"></div>
            商机线索管理
          </h2>
          <el-tag type="warning" effect="light" round class="border-none font-medium px-3">共 {{ total }} 个活跃商机</el-tag>
        </div>

        <div class="flex flex-wrap items-center gap-2 shrink-0 w-full md:w-auto">
          <el-popover placement="bottom-end" trigger="click" width="340" :offset="12">
            <template #reference>
              <el-button class="text-gray-500 hover:text-blue-600 px-3 border-none bg-slate-50 hover:bg-slate-100 transition-colors">
                <el-icon size="18"><Setting /></el-icon>
              </el-button>
            </template>
            <div class="font-bold text-gray-700 mb-3 border-b border-gray-100 pb-2 flex items-center">自定义列表属性</div>
            <div class="space-y-1">
              <div v-for="(key, index) in columnOrder" :key="key" class="flex items-center gap-1">
                <el-checkbox :model-value="showCols[key]" :label="getColumnLabel(key)" class="flex-1 !ml-0" @change="(checked) => toggleColumnVisibility(key, checked)" />
              </div>
            </div>
          </el-popover>

          <el-button type="primary" class="bg-gradient-to-r from-red-500 to-orange-500 hover:from-red-600 hover:to-orange-600 border-none shadow-lg shadow-red-500/30 font-medium px-5 transition-transform hover:-translate-y-0.5" @click="handleCreate">
            <el-icon class="mr-1"><Plus /></el-icon> 录入新商机
          </el-button>

          <el-button v-if="canAssign && selectedRows.length > 0" type="success" plain class="border-teal-200 bg-teal-50 text-teal-700" @click="openBatchAssign">
            批量分配 ({{ selectedRows.length }})
          </el-button>

          <el-button v-if="selectedRows.length > 0" type="warning" plain class="border-amber-200 bg-amber-50 text-amber-700" @click="handleBatchTransferToPool">
            转入公海 ({{ selectedRows.length }})
          </el-button>
        </div>
      </div>

      <div class="bg-white border border-slate-200 rounded-xl p-3 flex flex-col md:flex-row md:flex-wrap items-stretch md:items-center gap-3 shadow-sm">
        <el-input v-model="searchQuery" placeholder="检索商机名称、关联客户或电话..." class="w-full md:w-72 bg-slate-50 shrink-0" clearable @keyup.enter="loadLeadsData" @clear="loadLeadsData">
          <template #prefix><el-icon class="text-gray-400"><Search /></el-icon></template>
        </el-input>

        <el-select v-model="filterStatus" placeholder="商机阶段筛选" class="w-full md:w-40 bg-slate-50 shrink-0" clearable @change="loadLeadsData">
          <el-option v-for="item in dictStatus" :key="item.value" :label="item.label" :value="item.value" />
        </el-select>

        <el-dropdown trigger="click" @command="handleSortCommand" class="w-full md:w-auto">
          <el-button class="text-gray-600 hover:text-blue-600 bg-slate-50 border-gray-200 hover:bg-slate-100 w-full md:w-auto justify-start" plain>
            <el-icon class="mr-1"><Sort /></el-icon> {{ sortConfig.label || '默认排序' }}
          </el-button>
          <template #dropdown>
            <el-dropdown-menu class="min-w-[180px]">
              <el-dropdown-item command="lastFollowUp_desc" :class="{'text-blue-600 bg-blue-50': sortConfig.value === 'lastFollowUp_desc'}">最近跟进优先 (默认)</el-dropdown-item>
              <el-dropdown-item command="lastFollowUp_asc" :class="{'text-blue-600 bg-blue-50': sortConfig.value === 'lastFollowUp_asc'}">最久未联系优先</el-dropdown-item>
              <el-dropdown-item divided command="createTime_desc" :class="{'text-blue-600 bg-blue-50': sortConfig.value === 'createTime_desc'}">最新录入优先</el-dropdown-item>
              <el-dropdown-item command="level_desc" :class="{'text-blue-600 bg-blue-50': sortConfig.value === 'level_desc'}">高意向优先 (A-D)</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </div>

    <div class="flex-1 overflow-hidden p-4 bg-white">
      <el-table
        :data="sortedTableData"
        v-loading="loading"
        style="width: 100%"
        height="100%"
        class="custom-table"
        :header-cell-style="{ background: '#f8fafc', color: '#475569', fontWeight: '600' }"
        @selection-change="handleSelectionChange"
      >
        <el-table-column type="selection" width="50" align="center" />

        <el-table-column
          v-for="column in visibleColumnDefs"
          :key="column.key"
          :prop="column.prop"
          :label="getColumnLabel(column.key)"
          :min-width="column.minWidth"
          :width="column.width"
          :align="column.align"
        >
          <template v-if="column.key === 'project'" #default="scope">
            <div class="flex flex-col justify-center cursor-pointer group" @click="openDrawer(scope.row)">
              <span class="font-bold text-gray-800 text-[15px] group-hover:text-blue-600 transition-colors truncate">
                {{ scope.row.project || '未命名商机' }}
              </span>
              <div class="flex items-center gap-1 mt-1" v-if="scope.row.tags?.length">
                <el-tag v-for="tag in scope.row.tags.slice(0, 2)" :key="tag" size="small" type="info" class="border-none bg-slate-100 text-xs">{{ getTagLabel(tag) }}</el-tag>
                <span v-if="scope.row.tags.length > 2" class="text-xs text-gray-400">...</span>
              </div>
            </div>
          </template>

          <template v-else-if="column.key === 'customer_info'" #default="scope">
            <div class="flex flex-col">
              <div class="flex items-center gap-1.5">
                <el-icon class="text-gray-400"><User /></el-icon>
                <span class="font-medium text-gray-700">{{ scope.row.name }}</span>
              </div>
              <div class="flex items-center gap-1.5 text-xs text-gray-500 mt-0.5">
                <el-icon><Phone /></el-icon>
                <span>{{ scope.row.phone }}</span>
              </div>
              <div class="text-xs text-gray-400 truncate mt-0.5 w-full" v-if="scope.row.dynamicData?.company_name">
                <el-icon><OfficeBuilding /></el-icon> {{ scope.row.dynamicData.company_name }}
              </div>
            </div>
          </template>

          <template v-else-if="column.key === 'status'" #default="{ row }">
            <el-tag :type="getStatusColor(row.status).type" :effect="getStatusColor(row.status).effect" class="font-bold" size="default">
              {{ getStatusText(row.status) }}
            </el-tag>
          </template>

          <template v-else-if="column.key === 'level'" #default="scope">
            <span class="inline-flex items-center justify-center w-7 h-7 rounded-full text-sm font-bold shadow-sm" :class="getLevelStyle(scope.row.level)">
              {{ scope.row.level || '-' }}
            </span>
          </template>

          <template v-else-if="column.key === 'source'" #default="scope">
            <span class="text-gray-600 text-sm">{{ getSourceText(scope.row.source) }}</span>
          </template>

          <template v-else-if="column.key === 'lastFollowUp'" #default="scope">
            <div class="flex flex-col">
              <span class="text-gray-800 text-sm font-medium">{{ formatTimestamp(scope.row.lastFollowUp) }}</span>
              <span class="text-xs mt-1" :class="getDaysAgoClass(scope.row.lastFollowUp)">
                {{ getDaysAgoText(scope.row.lastFollowUp) }}
              </span>
            </div>
          </template>

          <template v-else-if="column.key === 'owner'" #default="scope">
            <div class="flex items-center gap-1.5">
               <el-avatar :size="24" class="bg-indigo-100 text-indigo-600 text-xs">{{ getOwnerDisplay(scope.row.owner).charAt(0) }}</el-avatar>
               <span class="text-gray-700 text-sm">{{ getOwnerDisplay(scope.row.owner) }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="动作" width="160" fixed="right" align="center">
          <template #default="scope">
            <el-button type="primary" size="small" class="w-full shadow-sm shadow-blue-500/30" @click.stop="openAddFollowUp(scope.row)">
              <el-icon class="mr-1"><Phone /></el-icon>写跟进
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div class="p-4 border-t border-gray-100 flex justify-end bg-slate-50 shrink-0">
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :page-sizes="[10, 20, 50]"
        layout="total, sizes, prev, pager, next"
        :total="total"
        background
        @size-change="loadLeadsData"
        @current-change="loadLeadsData"
      />
    </div>

    <LeadDetailDrawer v-model:visible="drawerVisible" :lead="selectedLead" @updated="loadLeadsData" />
    <CreateLeadDialog v-model:visible="createVisible" :assignee-options="assigneeOptions" :show-assignee="canAssign" @success="onCreateSuccess" />
    <AddFollowUpDialog v-model:visible="addFollowUpVisible" :lead="activeLeadForFollowUp" @success="onFollowUpSuccess" />
    <AssignLeadDialog v-model:visible="assignVisible" :leads="assigningLeads" :staff-options="assigneeOptions" @success="handleAssignConfirm" />
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { Search, Plus, Phone, Setting, Sort, User, OfficeBuilding } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import LeadDetailDrawer from '@/components/leads/LeadDetailDrawer.vue'
import CreateLeadDialog from '@/components/leads/CreateLeadDialog.vue'
import AddFollowUpDialog from '@/components/leads/AddFollowUpDialog.vue'
import AssignLeadDialog from '@/components/leads/AssignLeadDialog.vue'
import { getLeads, assignLeads, getAssignableStaff, transferLeadsToPool } from '@/api/leads'
import { useLeadMeta } from '@/composables/useLeadMeta'
import { getCurrentRole, getCurrentStaffId, getCurrentUser } from '@/utils/auth'

const searchQuery = ref('')
const filterStatus = ref('')

// 🚨 升级了缓存Key，强制重置列表视图，适配商机展示
const COLUMN_CONFIG_STORAGE_KEY = 'leads_table_column_config_v2'

// 重构列排序：商机名称优先，聚合客户信息
const BASE_STATIC_COLUMN_ORDER = ['project', 'customer_info', 'status', 'level', 'lastFollowUp', 'source', 'owner']
const DEFAULT_SHOW_COLS = { project: true, customer_info: true, status: true, level: true, lastFollowUp: true, source: true, owner: true }

const showCols = reactive({ ...DEFAULT_SHOW_COLS })
const columnOrder = ref([...BASE_STATIC_COLUMN_ORDER])
const columnConfigReady = ref(false)

const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)
const tableData = ref([])
const loading = ref(false)

const drawerVisible = ref(false)
const createVisible = ref(false)
const addFollowUpVisible = ref(false)
const selectedLead = ref(null)
const activeLeadForFollowUp = ref(null)
const selectedRows = ref([])

const assignVisible = ref(false)
const assigningLeads = ref([])
const assigneeOptions = ref([])
const ownerNameMap = ref({})
const canAssign = ref(false)

const currentStaffId = getCurrentStaffId()
const currentRole = getCurrentRole()
const currentUser = getCurrentUser()

const staticColumnOrder = computed(() => currentRole === 'sales' ? BASE_STATIC_COLUMN_ORDER.filter((key) => key !== 'owner') : BASE_STATIC_COLUMN_ORDER)

const { statusOptions, sourceOptions, tagOptions, getTagLabel, getBaseFieldLabel, loadLeadMeta } = useLeadMeta()

const handleSelectionChange = (rows) => { selectedRows.value = rows }

const loadAssignableStaff = async () => {
  if (currentRole === 'sales') {
    ownerNameMap.value = { [currentStaffId]: currentUser?.name || '我' }
    canAssign.value = false
    return
  }
  try {
    const data = await getAssignableStaff()
    const users = data.list || []
    ownerNameMap.value = users.reduce((acc, user) => { acc[user.id] = user.name; return acc }, {})
    assigneeOptions.value = users.map((user) => ({ id: user.id, label: `${user.name}${user.deptName ? ` (${user.deptName})` : ''}` }))
    canAssign.value = assigneeOptions.value.length > 0
  } catch (error) {
    canAssign.value = false
  }
}

const loadColumnConfig = () => {
  try {
    const raw = localStorage.getItem(COLUMN_CONFIG_STORAGE_KEY)
    if (!raw) {
      columnOrder.value = [...staticColumnOrder.value]
      return
    }
    const parsed = JSON.parse(raw)
    columnOrder.value = parsed.order || [...staticColumnOrder.value]
    Object.assign(showCols, parsed.visible || DEFAULT_SHOW_COLS)
  } catch (e) {
    columnOrder.value = [...staticColumnOrder.value]
  }
}

const saveColumnConfig = () => {
  if (!columnConfigReady.value) return
  localStorage.setItem(COLUMN_CONFIG_STORAGE_KEY, JSON.stringify({ order: columnOrder.value, visible: showCols }))
}

const toggleColumnVisibility = (key, checked) => { showCols[key] = !!checked }

const loadLeadsData = async () => {
  loading.value = true
  try {
    const res = await getLeads({
      page: currentPage.value, pageSize: pageSize.value,
      keyword: searchQuery.value || undefined, status: filterStatus.value || undefined,
    })
    tableData.value = res.list || res.items || res.data || res || []
    total.value = res.total || tableData.value.length
  } catch (error) { console.error('获取商机失败:', error) } finally { loading.value = false }
}

const getColumnLabel = (key) => {
  const labels = {
    project: '商机名称',
    customer_info: '关联客户',
    status: '跟进阶段',
    level: '商机评级',
    source: '线索来源',
    lastFollowUp: '最后跟进',
    owner: '负责人'
  }
  return labels[key] || key
}

const columnDefMap = {
  project: { key: 'project', prop: 'project', minWidth: 200 },
  customer_info: { key: 'customer_info', minWidth: 180 },
  status: { key: 'status', prop: 'status', minWidth: 120 },
  level: { key: 'level', prop: 'level', width: 90, align: 'center' },
  source: { key: 'source', prop: 'source', minWidth: 100 },
  lastFollowUp: { key: 'lastFollowUp', prop: 'lastFollowUp', width: 140 },
  owner: { key: 'owner', prop: 'owner', minWidth: 120 }
}

const visibleColumnDefs = computed(() => columnOrder.value.filter((key) => showCols[key]).map((key) => columnDefMap[key]).filter(Boolean))
const getOwnerDisplay = (ownerId) => !ownerId ? '--' : (ownerNameMap.value[ownerId] || '未知')
const dictStatus = computed(() => statusOptions.value || [])
const sourceLabelMap = computed(() => { const map = {}; for (const i of sourceOptions.value || []) if (i?.value) map[i.value] = i.label; return map })
const statusLabelMap = computed(() => { const map = {}; for (const i of dictStatus.value) if (i?.value) map[i.value] = i.label; return map })

onMounted(async () => {
  await loadLeadMeta(true)
  loadColumnConfig()
  columnConfigReady.value = true
  await loadAssignableStaff()
  await loadLeadsData()
})

watch(showCols, saveColumnConfig, { deep: true })

const getStatusColor = (status) => {
  const map = {
    'pending': { type: 'info', effect: 'plain' },
    'communicating': { type: 'primary', effect: 'light' },
    'deep_following': { type: 'primary', effect: 'dark' },
    'invited': { type: 'warning', effect: 'light' },
    'visited': { type: 'warning', effect: 'dark' },
    'deposit_paid': { type: 'success', effect: 'light' },
    'signed': { type: 'success', effect: 'dark' },
    'lost': { type: 'danger', effect: 'plain' },
    'invalid': { type: 'info', effect: 'plain' }
  }
  return map[status] || { type: 'info', effect: 'light' }
}

const getStatusText = (status) => statusLabelMap.value[status] || status || '未知阶段'
const getSourceText = (source) => sourceLabelMap.value[source] || source || '--'
const getLevelStyle = (level) => ({ 'A': 'bg-red-500 text-white', 'B': 'bg-orange-400 text-white', 'C': 'bg-blue-400 text-white', 'D': 'bg-gray-300 text-gray-600' }[level] || 'bg-gray-100 text-gray-400')

// 时间状态渲染逻辑
const formatTimestamp = (ts) => {
  if (!ts) return '尚未联系';
  const d = new Date(ts);
  return isNaN(d.getTime()) ? ts : `${d.getMonth()+1}月${d.getDate()}日 ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
}
const getDaysAgoText = (ts) => {
  if (!ts) return '请尽快首跟！'
  const diffDays = Math.floor((new Date() - new Date(ts)) / (1000 * 60 * 60 * 24))
  if (diffDays === 0) return '今日已跟进'
  if (diffDays === 1) return '昨日跟进'
  return `${diffDays}天未联系`
}
const getDaysAgoClass = (ts) => {
  if (!ts) return 'text-red-500 font-bold'
  const diffDays = Math.floor((new Date() - new Date(ts)) / (1000 * 60 * 60 * 24))
  if (diffDays > 7) return 'text-red-500'
  if (diffDays > 3) return 'text-orange-500'
  return 'text-green-500'
}

const sortConfig = reactive({ value: 'lastFollowUp_desc', label: '最近跟进优先' })
const handleSortCommand = (c) => { sortConfig.value = c; sortConfig.label = { 'createTime_desc': '最新录入优先', 'lastFollowUp_desc': '最近跟进优先', 'lastFollowUp_asc': '最久未联系', 'level_desc': '最高意向优先' }[c] || '默认' }

const sortedTableData = computed(() => {
  let result = [...tableData.value]
  result.sort((a, b) => {
    if (sortConfig.value === 'lastFollowUp_desc') return new Date(b.lastFollowUp || 0).getTime() - new Date(a.lastFollowUp || 0).getTime()
    if (sortConfig.value === 'lastFollowUp_asc') return new Date(a.lastFollowUp || 0).getTime() - new Date(b.lastFollowUp || 0).getTime()
    if (sortConfig.value === 'createTime_desc') return new Date(b.createdAt || 0).getTime() - new Date(a.createdAt || 0).getTime()
    if (sortConfig.value === 'level_desc') return (a.level || 'Z').localeCompare(b.level || 'Z')
    return 0
  })
  return result
})

const handleCreate = async () => { await loadAssignableStaff(); createVisible.value = true }
const onCreateSuccess = async () => { currentPage.value = 1; await loadLeadsData() }
const openDrawer = (row) => { selectedLead.value = row; drawerVisible.value = true }
const openAddFollowUp = (row) => { activeLeadForFollowUp.value = row; addFollowUpVisible.value = true }
const openBatchAssign = async () => { if (!canAssign.value) { return }; await loadAssignableStaff(); assigningLeads.value = [...selectedRows.value]; assignVisible.value = true }
const handleAssignConfirm = async (staffId) => {
  const leadIds = assigningLeads.value.map(i => i.id)
  if (leadIds.length === 0) return
  try { await assignLeads(leadIds, staffId); ElMessage.success('分配成功'); assignVisible.value = false; assigningLeads.value = []; selectedRows.value = []; await loadLeadsData() } catch (error) { ElMessage.error('分配失败') }
}
const handleBatchTransferToPool = async () => {
  const leadIds = selectedRows.value.map(i => i.id)
  if (leadIds.length === 0) return
  try { await ElMessageBox.confirm('确认将商机转入公海？', '确认退回', { type: 'warning', confirmButtonText: '转入公海' }); await transferLeadsToPool(leadIds); ElMessage.success(`操作成功`); selectedRows.value = []; await loadLeadsData() } catch (error) { }
}
const onFollowUpSuccess = (data) => { loadLeadsData() }
</script>

<style scoped>
.custom-table { --el-table-border-color: #f1f5f9; }
.custom-table :deep(.el-table__inner-wrapper::before) { display: none; }
.custom-table :deep(.el-table__row) { cursor: pointer; transition: background-color 0.2s; }
.custom-table :deep(.el-table__row:hover) { background-color: #f8fafc !important; }
</style>
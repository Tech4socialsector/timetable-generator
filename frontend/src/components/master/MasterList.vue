<template>
  <section class="tt-card min-w-0">
    <div class="tt-card-h">
      <div class="min-w-0"><h2>{{ def.label }}</h2><p>{{ def.intro }}</p></div>
      <button v-if="canEdit" type="button" class="tt-btn primary" @click="edit(null)">
        <span class="lucide-plus size-[18px]" aria-hidden="true" /> New {{ def.single }}
      </button>
    </div>
    <ErrorMessage v-if="list.list.error" :message="errorMessage(list.list.error)" />
    <DataTable v-else :table-key="`master-${listKey}`" :columns="def.columns" :rows="list.data || []" :loading="list.list.loading"
      :search-keys="def.search" :search-placeholder="`Search ${def.label.toLowerCase()}`" max-height="calc(100vh - 330px)" @row-click="edit" />
    <RecordDialog v-model:open="open" :doctype="def.doctype" :label="def.single" :record="current" :fields="def.form"
      :fixed="{ campus }" :readonly="!canEdit" :wide="false" @saved="changed" @deleted="changed" />
  </section>
</template>

<script setup>
import { ref } from 'vue'
import { createListResource, ErrorMessage } from 'frappe-ui'
import DataTable from '@/components/DataTable.vue'
import RecordDialog from '@/components/RecordDialog.vue'
import { errorMessage } from '@/utils/api'

const props = defineProps({
  campus: { type: String, required: true },
  listKey: { type: String, required: true },
  // one entry of masterLists(): { label, single, doctype, order, intro, fields, search, columns, form }
  def: { type: Object, required: true },
  canEdit: Boolean,
})
const emit = defineEmits(['changed'])

const list = createListResource({
  doctype: props.def.doctype,
  fields: ['name', ...props.def.fields],
  filters: { campus: props.campus },
  orderBy: props.def.order,
  pageLength: 5000,
  auto: true,
  onError: () => {},
})
const open = ref(false)
const current = ref(null)
function edit(row) {
  current.value = row
  open.value = true
}
function changed() {
  list.reload()
  emit('changed')
}
</script>

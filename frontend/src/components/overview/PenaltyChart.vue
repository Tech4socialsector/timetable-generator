<template>
  <section class="tt-card">
    <div class="tt-card-h">
      <div><h2>Penalty by version</h2><p>{{ summary }}</p></div>
      <router-link class="tt-btn sm" :to="{ name: 'Versions', params: { plan } }">Compare versions</router-link>
    </div>
    <div class="overflow-x-auto">
      <svg class="tt-chart block h-auto w-full" :viewBox="`0 0 ${W} ${H}`" :style="{ maxWidth: `${W}px` }" role="img" :aria-label="ariaLabel">
        <g v-for="t in ticks" :key="t">
          <line class="gl" :x1="PL" :x2="W - PR" :y1="y(t)" :y2="y(t)" />
          <text :x="PL - 8" :y="y(t) + 4" text-anchor="end">{{ fmt(t) }}</text>
        </g>
        <line class="ax" :x1="PL" :x2="W - PR" :y1="PT + CH" :y2="PT + CH" />
        <g v-for="(d, i) in data" :key="d.name" class="col" tabindex="0" :aria-label="tipText(d)"
          @mousemove="showTip($event, d)" @mouseleave="tip = null" @focus="showTip($event, d)" @blur="tip = null">
          <rect class="hit" :x="PL + cw * i" :y="PT" :width="cw" :height="CH + PB" />
          <path class="bm" :d="bar(cx(i) - bw / 2, cx(i) + bw / 2, y(d.objective), PT + CH)" />
          <text v-if="i === last || i === minI" class="lbl" :x="cx(i)" :y="y(d.objective) - 6" text-anchor="middle">{{ fmt(d.objective) }}</text>
          <text :x="cx(i)" :y="H - 10" text-anchor="middle">{{ short(d.version_label) }}</text>
        </g>
      </svg>
    </div>
    <details>
      <summary>Show as table</summary>
      <div class="tt-tbl-wrap mt-2">
        <table class="tt-tbl">
          <thead><tr><th>Version</th><th class="num">Penalty</th><th class="num">Soft issues</th><th class="num">Hard issues</th></tr></thead>
          <tbody><tr v-for="d in data" :key="d.name"><td>{{ d.version_label }}</td><td class="num">{{ fmt(d.objective) }}</td><td class="num">{{ d.soft_issues }}</td><td class="num">{{ d.hard_issues }}</td></tr></tbody>
        </table>
      </div>
    </details>
    <Teleport to="body"><div v-if="tip" class="tt-tip" :style="{ left: `${tip.x + 12}px`, top: `${tip.y + 12}px` }">{{ tip.text }}</div></Teleport>
  </section>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  plan: { type: String, required: true },
  // [{ name, version_label, objective, soft_issues, hard_issues }] oldest first
  data: { type: Array, required: true },
})

const H = 200, PL = 44, PR = 12, PT = 20, PB = 30, CH = H - PT - PB
const n = computed(() => props.data.length)
const W = computed(() => Math.max(360, n.value * 84 + 56))
const cw = computed(() => (W.value - PL - PR) / n.value)
const bw = computed(() => Math.min(40, cw.value * 0.5))
const cx = (i) => PL + cw.value * (i + 0.5)
const last = computed(() => n.value - 1)
const minI = computed(() => props.data.reduce((b, d, i) => (d.objective < props.data[b].objective ? i : b), 0))

const niceStep = (r) => { const m = 10 ** Math.floor(Math.log10(r || 1)), x = r / m; return (x <= 1 ? 1 : x <= 2 ? 2 : x <= 5 ? 5 : 10) * m }
const max = computed(() => Math.max(1, ...props.data.map((d) => d.objective || 0)))
const step = computed(() => Math.max(1, niceStep(max.value / 4))) // penalties are whole numbers
const top = computed(() => Math.ceil(max.value / step.value) * step.value)
const ticks = computed(() => { const t = []; for (let v = 0; v <= top.value + 1e-9; v += step.value) t.push(v); return t })
const y = (v) => PT + CH - ((v || 0) / top.value) * CH
function bar(x0, x1, yt, yb) {
  if (yb - yt <= 0) return ''
  const r = Math.min(4, (x1 - x0) / 2, yb - yt)
  return `M${x0} ${yb}V${yt + r}Q${x0} ${yt} ${x0 + r} ${yt}H${x1 - r}Q${x1} ${yt} ${x1} ${yt + r}V${yb}Z`
}
const fmt = (v) => Math.round(v || 0).toLocaleString('en-IN')
const short = (s) => (s && s.length > 12 ? `${s.slice(0, 11)}…` : s)
const tipText = (d) => `${d.version_label}\nPenalty ${fmt(d.objective)}\nSoft issues ${d.soft_issues}\nHard issues ${d.hard_issues}`
const ariaLabel = computed(() => `Penalty by version: ${props.data.map((d) => `${d.version_label} ${fmt(d.objective)}`).join(', ')}`)

const tip = ref(null)
function showTip(e, d) {
  const r = e.currentTarget.getBoundingClientRect()
  tip.value = { x: e.clientX || r.left + r.width / 2, y: e.clientY || r.top, text: tipText(d) }
}

const summary = computed(() => {
  const L = props.data[last.value], P = props.data[last.value - 1]
  if (!L) return ''
  const diff = P ? `, ${L.objective <= P.objective ? `${fmt(P.objective - L.objective)} lower` : `${fmt(L.objective - P.objective)} higher`} than ${P.version_label}` : ''
  return `Lower is better. ${L.version_label}: ${fmt(L.objective)}${diff}.`
})
</script>

<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="initError" class="error">{{ initError }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-header">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budgetLabel') }}</label>
          <span class="budget-value">{{ money(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          class="budget-slider"
          type="range"
          min="0"
          :max="sliderMax"
          :step="step"
        />
        <div class="budget-scale">
          <span>{{ money(0) }}</span>
          <span>{{ money(sliderMax) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ money(budget) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.recommendedTotal') }}</div>
          <div class="stat-value">{{ money(totalCost) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(remainingBudget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsCount') }}</div>
          <div class="stat-value">{{ lines.length }}</div>
        </div>
      </div>

      <div v-if="loadError" class="error">{{ loadError }}</div>

      <div v-if="orderSuccess" class="success-banner">
        <span>
          {{ t('restocking.orderSuccess', {
            orderNumber: orderSuccess.order_number,
            total: money(orderSuccess.total_cost),
            date: formatDate(orderSuccess.expected_delivery)
          }) }}
        </span>
        <router-link to="/orders" class="banner-link">{{ t('restocking.viewOrders') }}</router-link>
      </div>
      <div v-if="orderError" class="error">{{ orderError }}</div>

      <div class="card">
        <div class="card-header table-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ lines.length }})</h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="lines.length === 0 || submitting || !isInSync"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>
        <div v-if="lines.length === 0" class="empty-state">{{ t('restocking.empty') }}</div>
        <div v-else class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="line in lines" :key="line.item_sku">
                <td><strong>{{ line.item_sku }}</strong></td>
                <td>{{ translateProductName(line.item_name) }}</td>
                <td>
                  <span :class="['badge', line.trend]">{{ t(`trends.${line.trend}`) }}</span>
                </td>
                <td>{{ line.quantity }}</td>
                <td>{{ money(line.unit_cost) }}</td>
                <td><strong>{{ money(line.line_total) }}</strong></td>
                <td>{{ t('restocking.leadTimeDays', { days: line.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

    const loading = ref(true)
    const initError = ref(null)
    const loadError = ref(null)
    const orderError = ref(null)
    const orderSuccess = ref(null)
    const submitting = ref(false)

    // Slider value always stays in USD; only the display is converted (JPY)
    const budget = ref(0)
    const sliderMax = ref(0)
    const step = 10

    const lines = ref([])
    const totalCost = ref(0)
    const remainingBudget = ref(0)
    // Budget the displayed lines were computed for. While the slider is ahead of
    // it (debounce pending), the table is stale and the server would recompute a
    // different order from the new budget, so Place Order stays disabled.
    const recommendedBudget = ref(null)
    const isInSync = computed(() => recommendedBudget.value === budget.value)

    // Money display: USD values converted by currency util (JPY = USD * rate).
    // Decimals kept for USD so unit costs are not rounded to whole dollars.
    const money = (amount) => formatCurrencyWithDecimals(Number(amount) || 0, currentCurrency.value, 2)

    const formatDate = (value) => {
      // Date-only strings ("2026-12-08") parse as UTC midnight and would render a
      // day early west of UTC; append a time so they parse in local time instead.
      const isDateOnly = /^\d{4}-\d{2}-\d{2}$/.test(value || '')
      const date = new Date(isDateOnly ? `${value}T00:00:00` : value)
      if (isNaN(date.getTime())) return value || ''
      return date.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric', month: 'short', day: 'numeric'
      })
    }

    // Stale-response guard: every request gets an increasing id and only the
    // latest one may update state, so slow earlier responses are ignored.
    let requestSeq = 0
    const fetchRecommendations = async (value) => {
      const seq = ++requestSeq
      try {
        const data = await api.getRestockRecommendations(value)
        if (seq !== requestSeq) return
        lines.value = data.lines
        totalCost.value = data.total_cost
        remainingBudget.value = data.remaining_budget
        recommendedBudget.value = value
        loadError.value = null
      } catch (err) {
        if (seq !== requestSeq) return
        loadError.value = t('restocking.loadError') + ': ' + err.message
      }
    }

    // Debounce slider movement (~250ms) to avoid a request per tick
    let debounceTimer = null
    watch(budget, (value) => {
      // A changed budget invalidates any previous order confirmation
      orderSuccess.value = null
      orderError.value = null
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(() => fetchRecommendations(value), 250)
    })

    const placeOrder = async () => {
      if (submitting.value || lines.value.length === 0 || !isInSync.value) return
      submitting.value = true
      orderError.value = null
      orderSuccess.value = null
      // If the slider moves while the POST is in flight, the response describes
      // an order for a budget no longer on screen; don't show it as current.
      const submittedBudget = budget.value
      try {
        const order = await api.createRestockOrder(submittedBudget)
        if (submittedBudget === budget.value) orderSuccess.value = order
      } catch (err) {
        if (submittedBudget !== budget.value) return
        // FastAPI 422 responses carry a list in `detail`; only show plain messages
        const detail = err.response?.data?.detail
        orderError.value = typeof detail === 'string' ? detail : t('restocking.orderError')
      } finally {
        submitting.value = false
      }
    }

    onMounted(async () => {
      try {
        // Budget 0 call is only used to learn max_budget for the slider range
        const probe = await api.getRestockRecommendations(0)
        // Round up to a step multiple so the full max_budget is reachable by the slider
        sliderMax.value = Math.ceil(probe.max_budget / step) * step
        // Setting budget triggers the debounced watcher, which loads the initial recommendation
        // Snap to the slider step so the displayed value matches the thumb position
        budget.value = Math.round(probe.max_budget / 2 / step) * step
      } catch (err) {
        initError.value = t('restocking.loadError') + ': ' + err.message
      } finally {
        loading.value = false
      }
    })

    onBeforeUnmount(() => clearTimeout(debounceTimer))

    return {
      t,
      loading,
      initError,
      loadError,
      orderError,
      orderSuccess,
      submitting,
      budget,
      sliderMax,
      step,
      lines,
      totalCost,
      remainingBudget,
      money,
      formatDate,
      placeOrder,
      isInSync,
      translateProductName
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: var(--space-6);
  margin-bottom: var(--space-6);
}

.budget-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: var(--space-4);
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.budget-value {
  font-size: 1.75rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #3b82f6;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.813rem;
  color: #64748b;
  margin-top: var(--space-1);
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.place-order-btn {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  padding: var(--space-2) var(--space-5);
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--space-4);
  background: #d1fae5;
  border: 1px solid #10b981;
  color: #065f46;
  border-radius: 8px;
  padding: var(--space-3) var(--space-5);
  margin-bottom: var(--space-6);
  font-size: 0.875rem;
  font-weight: 500;
}

.banner-link {
  color: #065f46;
  font-weight: 700;
  text-decoration: underline;
  white-space: nowrap;
}

.empty-state {
  padding: var(--space-8);
  text-align: center;
  color: #64748b;
}
</style>

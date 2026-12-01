<template>
  <header class="topbar">
    <button
      class="menu-btn"
      type="button"
      :aria-label="t('nav.openMenu')"
      aria-controls="app-sidebar"
      :aria-expanded="menuOpen ? 'true' : 'false'"
      @click="$emit('open-menu')"
    >
      <AppIcon name="menu" class="icon" />
    </button>
    <div class="topbar-actions"><slot name="actions" /></div>
  </header>
</template>

<script setup>
import AppIcon from './AppIcon.vue'
import { useI18n } from '../composables/useI18n'

defineProps({ menuOpen: Boolean })
defineEmits(['open-menu'])

const { t } = useI18n()
</script>

<style scoped>
.topbar {
  flex: none;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: var(--topbar-height);
  padding: 0 var(--page-padding);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
  position: relative;
  /* Stacking context so language/profile dropdowns (z-index 1000 inside) stay above page content */
  z-index: var(--z-topbar);
}

.topbar-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.menu-btn {
  display: none;
  border: 0;
  background: none;
  padding: var(--space-2);
  border-radius: var(--radius-sm);
  color: var(--color-text-secondary);
  cursor: pointer;
}
.menu-btn:hover { background: var(--color-bg); }
.icon { width: 20px; height: 20px; display: block; }

@media (max-width: 1023px) { .menu-btn { display: inline-flex; } }

/* Narrow screens: compact the language/profile widgets to icons so the bar stays balanced.
   The widgets are moved intact; this only hides their text via :deep. */
@media (max-width: 640px) {
  .topbar-actions { gap: var(--space-2); }
  .topbar-actions :deep(.language-label),
  .topbar-actions :deep(.profile-name) { display: none; }
}
</style>

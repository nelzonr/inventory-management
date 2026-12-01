<template>
  <aside
    id="app-sidebar"
    class="sidebar"
    :class="{ collapsed, 'mobile-open': mobileOpen }"
    :aria-label="t('nav.mainNavigation')"
  >
    <div class="sidebar-brand">
      <span class="brand-mark" aria-hidden="true">CC</span>
      <div class="brand-text">
        <span class="brand-name">{{ t('nav.companyName') }}</span>
        <span class="brand-subtitle">{{ t('nav.subtitle') }}</span>
      </div>
    </div>

    <nav class="sidebar-nav">
      <!-- Home route '/' needs exact matching or it would be active on every page -->
      <router-link
        v-for="item in items"
        :key="item.to"
        :to="item.to"
        class="nav-item"
        :active-class="item.exact ? '' : 'is-active'"
        exact-active-class="is-active"
        :title="collapsed ? item.label : undefined"
      >
        <AppIcon :name="item.icon" class="nav-icon" />
        <span class="nav-label">{{ item.label }}</span>
      </router-link>
    </nav>

    <button
      class="collapse-btn"
      type="button"
      :aria-label="collapsed ? t('nav.expandSidebar') : t('nav.collapseSidebar')"
      :title="collapsed ? t('nav.expandSidebar') : undefined"
      @click="$emit('toggle-collapse')"
    >
      <AppIcon :name="collapsed ? 'chevrons-right' : 'chevrons-left'" class="nav-icon" />
      <span class="nav-label">{{ t('nav.collapseSidebar') }}</span>
    </button>
  </aside>
</template>

<script setup>
import AppIcon from './AppIcon.vue'
import { useI18n } from '../composables/useI18n'

defineProps({
  // [{ to, label, icon, exact }]
  items: { type: Array, required: true },
  collapsed: Boolean,
  mobileOpen: Boolean
})
defineEmits(['toggle-collapse'])

const { t } = useI18n()
</script>

<style scoped>
.sidebar {
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
  background: var(--color-sidebar-bg);
  color: var(--color-sidebar-text);
  padding: var(--space-4) var(--space-3);
  z-index: var(--z-sidebar);
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-height: 40px;
  padding: 0 var(--space-2);
  margin-bottom: var(--space-6);
}

.brand-mark {
  flex: none;
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: var(--radius-md);
  background: var(--color-accent);
  color: #fff;
  font-weight: 700;
  font-size: var(--font-size-sm);
}

.brand-text { display: flex; flex-direction: column; min-width: 0; }

.brand-name {
  color: var(--color-sidebar-text-active);
  font-weight: 600;
  font-size: var(--font-size-base);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-subtitle {
  font-size: var(--font-size-xs);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  flex: 1;
  overflow-y: auto;
}

.nav-item,
.collapse-btn {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: 40px;
  padding: 0 var(--space-3);
  border-radius: var(--radius-md);
  color: inherit;
  text-decoration: none;
  font-weight: 500;
  font-size: var(--font-size-base);
  white-space: nowrap;
  transition: background var(--transition), color var(--transition);
}

.nav-item:hover,
.collapse-btn:hover {
  background: var(--color-sidebar-item-hover);
  color: var(--color-sidebar-text-active);
}

.nav-item.is-active {
  background: var(--color-sidebar-item-active);
  color: var(--color-sidebar-text-active);
}

.nav-item:focus-visible,
.collapse-btn:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

.nav-icon { flex: none; width: 20px; height: 20px; }

.collapse-btn {
  border: 0;
  background: none;
  cursor: pointer;
  font-family: inherit;
  margin-top: var(--space-4);
}

/* Collapsed: labels hidden visually but kept for screen readers; items centered */
.sidebar.collapsed .nav-label,
.sidebar.collapsed .brand-text {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}
.sidebar.collapsed .nav-item,
.sidebar.collapsed .collapse-btn { justify-content: center; padding: 0; }
.sidebar.collapsed .sidebar-brand { justify-content: center; padding: 0; }

/* Below 1024px the sidebar is an off-canvas drawer and always shows labels */
@media (max-width: 1023px) {
  .sidebar {
    position: fixed;
    inset: 0 auto 0 0;
    width: var(--sidebar-width);
    transform: translateX(-100%);
    transition: transform var(--transition);
    visibility: hidden;
  }
  .sidebar.mobile-open {
    transform: none;
    visibility: visible;
    box-shadow: var(--shadow-md);
  }
  .collapse-btn { display: none; }
  .sidebar.collapsed .nav-label,
  .sidebar.collapsed .brand-text {
    position: static; width: auto; height: auto; clip: auto; overflow: visible;
  }
  .sidebar.collapsed .nav-item { justify-content: flex-start; padding: 0 var(--space-3); }
  .sidebar.collapsed .sidebar-brand { justify-content: flex-start; padding: 0 var(--space-2); }
}
</style>

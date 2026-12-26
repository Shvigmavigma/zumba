<script setup>
// A picture of the site: what is there now, and a click on it picks another.
// Pictures that go through the cropper are saved there; one that waits (a GIF,
// a weather picture) shows here first, with the button that uploads it.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Check, ImagePlus, Upload } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

const props = defineProps({
  label: { type: String, required: true },
  /** What the picture is of, for screen readers, when the label alone is not enough. */
  context: { type: String, default: '' },
  src: { type: String, default: '' },
  file: { type: Object, default: null },
  saving: { type: Boolean, default: false },
  saved: { type: Boolean, default: false },
  /** The theme the picture is seen on, whatever the page's own is. */
  surface: { type: String, default: '' },
  shape: { type: String, default: 'wide' }
})
const emit = defineEmits(['pick', 'upload'])
const { t } = useI18n()

const pending = ref('')
// An address with no picture behind it reads as an empty slot.
const broken = ref(false)
watch(() => props.src, () => { broken.value = false })
const shown = computed(() => pending.value || (broken.value ? '' : props.src))
function release() {
  if (pending.value) URL.revokeObjectURL(pending.value)
  pending.value = ''
}
watch(() => props.file, (file) => {
  release()
  if (file) pending.value = URL.createObjectURL(file)
}, { immediate: true })
onBeforeUnmount(release)
</script>

<template>
  <div v-flow class="image-slot" :class="[`is-${shape}`, surface && `on-${surface}`]">
    <label class="image-slot__pick" :class="{ 'is-pending': pending, 'is-busy': saving }">
      <input class="ui-sr" type="file" accept="image/png,image/jpeg,image/webp,image/gif" :aria-label="[context, label].filter(Boolean).join(': ')" :disabled="saving" @change="emit('pick', $event)" />
      <img v-if="shown" :src="shown" alt="" @error="broken = !pending" />
      <span v-else class="image-slot__empty"><ImagePlus :size="20" aria-hidden="true" />{{ t('adminUsers.pickFile') }}</span>
      <span v-if="shown" class="image-slot__over" aria-hidden="true"><ImagePlus :size="16" />{{ t('adminUsers.replaceFile') }}</span>
    </label>
    <div v-flow class="image-slot__foot">
      <span class="image-slot__label">{{ label }}</span>
      <span role="status"><span v-if="saved && !file" class="adm-saved"><Check :size="14" aria-hidden="true" />{{ t('common.saved') }}</span></span>
    </div>
    <button v-if="file" class="ui-btn ui-btn--primary ui-btn--sm" type="button" :disabled="saving" @click="emit('upload')">
      <Upload :size="15" aria-hidden="true" />
      {{ saving ? t('common.uploading') : t('common.upload') }}
    </button>
  </div>
</template>

<style scoped>
.image-slot {
  display: grid;
  align-content: start;
  gap: 8px;
  min-width: 0;
}

.image-slot__pick {
  position: relative;
  display: grid;
  place-items: center;
  height: 104px;
  overflow: hidden;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-sm);
  background: var(--c-sunken);
  color: var(--c-text-2);
  cursor: pointer;
  transition: border-color var(--dur-1);
}

.image-slot__pick:hover {
  border-color: var(--c-blue-line);
}

.image-slot__pick:focus-within {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.image-slot__pick.is-pending {
  border-color: var(--bm-blue-bright);
}

.image-slot__pick.is-busy {
  cursor: progress;
}

/* The page behind a light or a dark theme's picture (the two values of --c-bg). */
.on-light .image-slot__pick {
  background: #eef1f7;
  color: #3a4559;
}

.on-dark .image-slot__pick {
  background: var(--logo-preview-dark);
  color: #a8b3c7;
}

.image-slot__pick img {
  max-width: 84%;
  max-height: 76px;
  object-fit: contain;
}

.is-square .image-slot__pick,
.is-round .image-slot__pick {
  width: 104px;
}

.is-round .image-slot__pick {
  border-radius: 50%;
}

.is-round .image-slot__pick img {
  width: 100%;
  max-width: none;
  height: 100%;
  max-height: none;
  object-fit: cover;
}

.image-slot__empty,
.image-slot__over {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 600;
}

.image-slot__empty {
  flex-direction: column;
  padding: 8px;
  text-align: center;
}

.image-slot__over {
  position: absolute;
  inset: 0;
  justify-content: center;
  background: rgba(2, 4, 9, 0.72);
  color: #fff;
  opacity: 0;
  transition: opacity var(--dur-1);
}

@media (hover: hover) and (pointer: fine) {
  .image-slot__pick:hover .image-slot__over {
    opacity: 1;
  }
}

.image-slot__pick:focus-within .image-slot__over {
  opacity: 1;
}

.image-slot__foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 4px 8px;
}

.image-slot__label {
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 550;
}
</style>

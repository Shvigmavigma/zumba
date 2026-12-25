<script setup>
// The car of an entry. In a multiclass race the class comes first and the list
// holds the cars of that class only; otherwise it is one list of allowed cars.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Car, Layers } from 'lucide-vue-next'
import FormField from '../ui/FormField.vue'
import { classOfCar } from '../carClasses'

const props = defineProps({
  cars: { type: Array, default: () => [] },
  /** Classes with their cars, [{ name, cars }]; fewer than two means no choice of class. */
  classes: { type: Array, default: () => [] },
  hint: { type: String, default: '' },
  disabled: { type: Boolean, default: false }
})
const car = defineModel({ type: String, default: '' })
const { t } = useI18n()

const className = ref('')
const classCars = computed(() => props.classes.find((item) => item.name === className.value)?.cars || [])

// A car set from outside (an entry being edited) brings its class along.
watch([car, () => props.classes], () => {
  if (car.value && !classCars.value.includes(car.value)) className.value = classOfCar(props.classes, car.value)
}, { immediate: true })

function pickClass(event) {
  className.value = event.target.value
  car.value = classCars.value.length === 1 ? classCars.value[0] : ''
}
</script>

<template>
  <div v-if="classes.length > 1" class="car-field">
    <FormField v-slot="{ id, describedBy }" :label="t('fields.class')" :hint="hint && t('carField.classHint')" :icon="Layers" required>
      <select :id="id" :value="className" class="ui-select" required :disabled="disabled" :aria-describedby="describedBy" @change="pickClass">
        <option value="" disabled>{{ t('carField.chooseClass') }}</option>
        <option v-for="item in classes" :key="item.name" :value="item.name">{{ item.name }}</option>
      </select>
    </FormField>
    <FormField v-slot="{ id, describedBy }" :label="t('common.car')" :hint="hint && t('carField.carHint')" :icon="Car" required>
      <select :id="id" v-model="car" class="ui-select" required :disabled="disabled || !className" :aria-describedby="describedBy">
        <option value="" disabled>{{ className ? t('carField.chooseCar') : t('carField.classFirst') }}</option>
        <option v-for="item in classCars" :key="item" :value="item">{{ item }}</option>
      </select>
    </FormField>
  </div>
  <FormField v-else v-slot="{ id, describedBy }" :label="t('common.car')" :hint="hint" :icon="Car">
    <select :id="id" v-model="car" class="ui-select" :disabled="disabled" :aria-describedby="describedBy">
      <option v-if="!cars.length" value="">TBD</option>
      <option v-for="item in cars" :key="item" :value="item">{{ item }}</option>
    </select>
  </FormField>
</template>

<style scoped>
/* Takes the whole row of the form it stands in, so the class stays next to its cars. */
.car-field {
  display: grid;
  grid-column: 1 / -1;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr));
  gap: 16px;
}
</style>

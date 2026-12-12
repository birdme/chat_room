import { computed, defineComponent, h, inject, provide } from 'vue'

export const ElButtonStub = defineComponent({
  name: 'ElButton',
  emits: ['click'],
  setup(_, { slots, emit, attrs }) {
    return () =>
      h(
        'button',
        {
          ...attrs,
          onClick: (event) => {
            if (!attrs.disabled) emit('click', event)
          },
        },
        slots.default?.()
      )
  },
})

export const ElInputStub = defineComponent({
  name: 'ElInput',
  props: {
    modelValue: { type: [String, Number], default: '' },
  },
  emits: ['update:modelValue', 'keydown'],
  setup(props, { emit }) {
    return () =>
      h('textarea', {
        value: props.modelValue,
        onInput: (event) => emit('update:modelValue', event.target.value),
      })
  },
})

export const ElTagStub = defineComponent({
  name: 'ElTag',
  setup(_, { slots }) {
    return () => h('span', { class: 'el-tag-stub' }, slots.default?.())
  },
})

export const ElDialogStub = defineComponent({
  name: 'ElDialog',
  props: {
    modelValue: { type: Boolean, default: false },
  },
  setup(props, { slots }) {
    return () =>
      props.modelValue
        ? h('div', { class: 'el-dialog-stub' }, [
            slots.default?.(),
            slots.footer?.(),
          ])
        : null
  },
})

export const ElSelectStub = defineComponent({
  name: 'ElSelect',
  props: {
    modelValue: { type: [String, Number], default: '' },
  },
  emits: ['update:modelValue'],
  setup(_, { slots }) {
    return () => h('div', { class: 'el-select-stub' }, slots.default?.())
  },
})

export const ElOptionStub = defineComponent({
  name: 'ElOption',
  props: {
    label: { type: String, default: '' },
  },
  setup(props) {
    return () => h('span', props.label)
  },
})

export const ElBadgeStub = defineComponent({
  name: 'ElBadge',
  props: {
    value: { type: [String, Number], default: '' },
    hidden: { type: Boolean, default: false },
  },
  setup(props, { slots }) {
    return () =>
      h('span', { class: 'el-badge-stub' }, [
        slots.default?.(),
        !props.hidden && props.value ? h('sup', { class: 'badge-value' }, String(props.value)) : null,
      ])
  },
})

export const ElFormStub = defineComponent({
  name: 'ElForm',
  props: {
    model: { type: Object, default: () => ({}) },
    rules: { type: Object, default: () => ({}) },
  },
  setup(_, { slots, expose, attrs }) {
    expose({ validate: () => Promise.resolve(true) })
    return () =>
      h(
        'form',
        {
          ...attrs,
          onSubmit: (event) => {
            event.preventDefault()
            attrs.onSubmit?.(event)
          },
        },
        slots.default?.()
      )
  },
})

export const ElFormItemStub = defineComponent({
  name: 'ElFormItem',
  props: {
    label: { type: String, default: '' },
  },
  setup(props, { slots }) {
    return () => h('div', { class: 'el-form-item-stub' }, [props.label, slots.default?.()])
  },
})

export const ElCardStub = defineComponent({
  name: 'ElCard',
  setup(_, { slots }) {
    return () => h('div', { class: 'el-card-stub' }, [slots.header?.(), slots.default?.()])
  },
})

export const ElDescriptionsStub = defineComponent({
  name: 'ElDescriptions',
  setup(_, { slots }) {
    return () => h('div', { class: 'el-descriptions-stub' }, slots.default?.())
  },
})

export const ElDescriptionsItemStub = defineComponent({
  name: 'ElDescriptionsItem',
  props: {
    label: { type: String, default: '' },
  },
  setup(props, { slots }) {
    return () => h('div', { class: 'el-descriptions-item-stub' }, [props.label, slots.default?.()])
  },
})

export const ElRadioGroupStub = defineComponent({
  name: 'ElRadioGroup',
  setup(_, { slots }) {
    return () => h('div', { class: 'el-radio-group-stub' }, slots.default?.())
  },
})

export const ElRadioStub = defineComponent({
  name: 'ElRadio',
  props: {
    value: { type: String, default: '' },
  },
  setup(_, { slots }) {
    return () => h('label', { class: 'el-radio-stub' }, slots.default?.())
  },
})

export const ElContainerStub = defineComponent({
  name: 'ElContainer',
  setup(_, { slots }) {
    return () => h('div', { class: 'el-container-stub' }, slots.default?.())
  },
})

export const ElAsideStub = defineComponent({
  name: 'ElAside',
  setup(_, { slots }) {
    return () => h('aside', { class: 'el-aside-stub' }, slots.default?.())
  },
})

export const ElMainStub = defineComponent({
  name: 'ElMain',
  setup(_, { slots }) {
    return () => h('main', { class: 'el-main-stub' }, slots.default?.())
  },
})

export const ElConfigProviderStub = defineComponent({
  name: 'ElConfigProvider',
  setup(_, { slots }) {
    return () => h('div', { class: 'el-config-provider-stub' }, slots.default?.())
  },
})

export const ElTableStub = defineComponent({
  name: 'ElTable',
  props: {
    data: { type: Array, default: () => [] },
  },
  setup(props, { slots }) {
    provide('el_table_rows', computed(() => props.data))
    return () => h('div', { class: 'el-table-stub' }, slots.default?.())
  },
})

export const ElTableColumnStub = defineComponent({
  name: 'ElTableColumn',
  props: {
    prop: { type: String, default: '' },
    label: { type: String, default: '' },
  },
  setup(props, { slots }) {
    const rows = inject('el_table_rows', computed(() => []))
    return () =>
      h(
        'div',
        { class: 'el-table-column-stub' },
        rows.value.map((row, index) =>
          h(
            'div',
            { class: 'el-table-row-stub', key: row.id ?? index },
            slots.default ? slots.default({ row }) : String(row[props.prop] ?? '')
          )
        )
      )
  },
})

export function elementStubs() {
  return {
    'el-button': ElButtonStub,
    'el-input': ElInputStub,
    'el-tag': ElTagStub,
    'el-dialog': ElDialogStub,
    'el-select': ElSelectStub,
    'el-option': ElOptionStub,
    'el-badge': ElBadgeStub,
    'el-form': ElFormStub,
    'el-form-item': ElFormItemStub,
    'el-card': ElCardStub,
    'el-descriptions': ElDescriptionsStub,
    'el-descriptions-item': ElDescriptionsItemStub,
    'el-radio-group': ElRadioGroupStub,
    'el-radio': ElRadioStub,
    'el-container': ElContainerStub,
    'el-aside': ElAsideStub,
    'el-main': ElMainStub,
    'el-config-provider': ElConfigProviderStub,
    'el-table': ElTableStub,
    'el-table-column': ElTableColumnStub,
  }
}

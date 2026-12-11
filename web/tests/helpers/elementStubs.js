import { defineComponent, h } from 'vue'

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

export function elementStubs() {
  return {
    'el-button': ElButtonStub,
    'el-input': ElInputStub,
    'el-tag': ElTagStub,
    'el-dialog': ElDialogStub,
    'el-select': ElSelectStub,
    'el-option': ElOptionStub,
  }
}

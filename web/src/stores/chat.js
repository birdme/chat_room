import { defineStore } from 'pinia'
import { ref } from 'vue'
import axios from '@/utils/axios'

export const useChatStore = defineStore('chat', () => {
  const messages = ref({})
  const channels = ref([])
  const currentChannel = ref('')
  const onlineUsers = ref([])
  const loading = ref(false)

  async function fetchChannels() {
    const res = await axios.get('/api/channels')
    channels.value = res.data
  }

  async function fetchMessages(channelName) {
    loading.value = true
    try {
      const res = await axios.get('/api/messages/' + channelName)
      messages.value[channelName] = res.data
    } finally {
      loading.value = false
    }
  }

  function appendMessage(channelName, msg) {
    if (!messages.value[channelName]) {
      messages.value[channelName] = []
    }
    messages.value[channelName].push(msg)
  }

  function setCurrentChannel(name) {
    currentChannel.value = name
  }

  return { messages, channels, currentChannel, onlineUsers, loading, fetchChannels, fetchMessages, appendMessage, setCurrentChannel }
})

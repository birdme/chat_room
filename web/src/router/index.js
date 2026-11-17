import { createRouter, createWebHashHistory } from 'vue-router'
import { useUserStore } from '@/stores/user'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { guest: true }
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('@/views/Register.vue'),
    meta: { guest: true }
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    meta: { requiresAuth: true },
    redirect: '/channels',
    children: [
      {
        path: 'channels',
        name: 'Channels',
        component: () => import('@/views/Channels.vue')
      },
      {
        path: 'chat/:id',
        name: 'ChatRoom',
        component: () => import('@/views/ChatRoom.vue'),
        props: true
      },
      {
        path: 'friends',
        name: 'Friends',
        component: () => import('@/views/Friends.vue')
      },
      {
        path: 'settings',
        name: 'Settings',
        component: () => import('@/views/Settings.vue')
      }
    ]
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/channels'
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const store = useUserStore()
  if (to.meta.requiresAuth && !store.isLoggedIn) {
    next({ name: 'Login', query: { redirect: to.fullPath } })
  } else if (to.meta.guest && store.isLoggedIn) {
    next({ path: '/channels' })
  } else {
    next()
  }
})

export default router

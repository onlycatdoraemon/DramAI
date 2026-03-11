import { createRouter, createWebHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore, useAppStore } from '../store'  // 导入两个 store

// 懒加载组件
const Login = () => import('../views/Login.vue')
const Register = () => import('../views/Register.vue')
const Main = () => import('../views/Main.vue')
const Characters = () => import('../views/Characters.vue')
const Conversations = () => import('../views/Conversations.vue')
const AIToolbox = () => import('../views/AIToolbox.vue')
const Settings = () => import('../views/Settings.vue')
const UserProfile = () => import('../components/UserProfile.vue')

const routes = [
  {
    path: '/',
    redirect: '/login'
  },
  {
    path: '/login',
    name: 'Login',
    component: Login,
    meta: { requiresAuth: false }
  },
  {
    path: '/register',
    name: 'Register',
    component: Register,
    meta: { requiresAuth: false }
  },
  {
    path: '/main',
    name: 'Main',
    component: Main,
    meta: { requiresAuth: true },
    children: [
      {
        path: 'characters',
        name: 'Characters',
        component: Characters,
        meta: { requiresAuth: true }
      },
      {
        path: 'conversations',
        name: 'Conversations',
        component: Conversations,
        meta: { requiresAuth: true }
      },
      {
        path: 'ai-toolbox',
        name: 'AIToolbox',
        component: AIToolbox,
        meta: { requiresAuth: true }
      },
      {
        path: 'settings',
        name: 'Settings',
        component: Settings,
        meta: { requiresAuth: true }
      },
      {
        path: 'profile',
        name: 'Profile',
        component: UserProfile,
        meta: { requiresAuth: true }
      }
    ]
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/login'
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫
router.beforeEach(async (to, from, next) => {
  // 1. 处理需要认证的路由
  if (to.meta.requiresAuth) {
    const authStore = useAuthStore()
    // 检查 token 是否存在
    if (!authStore.token) {
      return next({ name: 'Login' })
    }
    // 验证 token 有效性（checkAuth 内部会处理无效情况）
    const isValid = await authStore.checkAuth()
    if (!isValid) {
      return next({ name: 'Login' })
    }
  }

  // 2. 处理已登录用户访问登录/注册页
  const authStore = useAuthStore() // 可复用，但重新获取也无妨
  if (!to.meta.requiresAuth && authStore.token && (to.name === 'Login' || to.name === 'Register')) {
    return next({ name: 'Characters' })
  }

  // 3. 检查对话生成状态，防止切换页面
  const appStore = useAppStore()
  if (appStore.isGenerating && to.name !== 'Conversations') {
    ElMessage.warning('正在生成对话，请稍后再切换页面')
    return next(false) // 阻止导航
  }

  // 4. 所有检查通过，放行
  next()
})

export default router
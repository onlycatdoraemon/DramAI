<template>
    <div class="wechat-layout">
        <!-- 左侧边栏 -->
        <div class="sidebar">
            <div
                v-for="item in menuItems"
                :key="item.name"
                :class="['sidebar-item', { active: activeMenu === item.name }]"
                @click="handleMenuClick(item)"
                :title="item.title"
            >
                <component :is="item.icon" />
            </div>
        </div>

        <!-- 主内容区 -->
        <div class="main-content">
            <router-view />
        </div>
    </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
    User,
    ChatDotRound,
    MagicStick,
    Setting,
    UserFilled
} from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()

const menuItems = [
    { name: 'Characters', title: '角色设定', icon: User, path: '/main/characters' },
    { name: 'Conversations', title: 'Agent对话', icon: ChatDotRound, path: '/main/conversations' },
    { name: 'AIToolbox', title: 'AI工具箱', icon: MagicStick, path: '/main/ai-toolbox' },
    { name: 'Settings', title: '基础设置', icon: Setting, path: '/main/settings' },
    { name: 'Profile', title: '用户资料', icon: UserFilled, path: '/main/profile' }
]

const activeMenu = ref('Characters')

// 监听路由变化更新激活菜单
watch(() => route.name, (name) => {
    activeMenu.value = name
}, { immediate: true })

const handleMenuClick = (item) => {
    router.push(item.path)
    activeMenu.value = item.name
}
</script>

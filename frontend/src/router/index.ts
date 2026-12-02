import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import OpinionReviewView from '@/views/OpinionReviewView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/opinion-review', name: 'opinion-review', component: OpinionReviewView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router

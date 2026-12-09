import { createRouter, createWebHistory } from 'vue-router'

/**
 * 主站路由共用同一个 App 组件，切换时复用数据、筛选和弹窗。
 * 《同价之城》使用独立的路由组件，只在访问作品时加载。
 *
 *   /       地图视图
 *   /list   街道列表 / 小区明细
 *   /data   数据下载说明
 *
 * 其余筛选条件仍然放在 query 里（?district=东城区&street=东华门街道…），
 * 规则见 utils/urlState.js。这样做的好处是 Vercel Analytics 能按 / 和 /list
 * 分开统计访问量——只靠 query 的话所有访问都会算在同一个页面上。
 */

const MainSite = () => import('./App.vue')

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'map', component: MainSite },
    { path: '/list', name: 'list', component: MainSite },
    { path: '/data', name: 'data', component: MainSite },
    // 作业 1 共用主站导航，作业 2 使用独立的全屏页面。
    { path: '/fold', name: 'fold', component: MainSite },
    { path: '/one-price', name: 'one-price', component: () => import('./components/OnePriceView.vue') },
    // 其余路径一律回首页，避免直接访问 /xxx 白屏
    { path: '/:pathMatch(.*)*', name: 'fallback', component: MainSite },
  ],
})

router.beforeEach((to) => {
  // 统一去掉尾斜杠：/list/ 和 /list 视为同一页，否则 route.path 对不上，视图判断会落回地图
  if (to.path.length > 1 && to.path.endsWith('/')) {
    return { path: to.path.replace(/\/+$/, ''), query: to.query, hash: to.hash, replace: true }
  }

  if (to.name === 'one-price') return true

  const { view, ...rest } = to.query

  // 兼容早期写法：?view=list 现在搬到路径上，其余参数原样保留
  if (view === 'list' && to.path !== '/list') {
    return { path: '/list', query: rest, hash: '', replace: true }
  }
  if (view === 'data' && to.path !== '/data') {
    return { path: '/data', query: rest, hash: '', replace: true }
  }
  if (view && view !== 'list' && view !== 'data' && (to.path === '/list' || to.path === '/data')) {
    return { path: '/', query: rest, hash: '', replace: true }
  }
  if (view) {
    return { path: to.path, query: rest, hash: to.hash, replace: true }
  }

  // 更早的版本用 #/streets 标记列表页
  if (to.hash.startsWith('#/streets')) {
    return { path: '/list', query: to.query, hash: '', replace: true }
  }

  if (to.path !== '/' && to.path !== '/list' && to.path !== '/data' && to.path !== '/fold') {
    return { path: '/', query: to.query, hash: '', replace: true }
  }
  return true
})

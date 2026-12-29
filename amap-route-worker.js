// 只处理本项目高德插件的路线查询。站点、地图瓦片和其他页面资源继续由浏览器直接加载。
const service = 'https://byd-flashcharge-pages-api.netlify.app/_AMapService';
const endpoints = new Set(['/v3/assistant/inputtips', '/v3/geocode/geo', '/v3/direction/driving']
  .map(path => service + path));

self.addEventListener('install', event => event.waitUntil(self.skipWaiting()));
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

/** 按 JSON 读取跨域响应，仅把已解析的数据传给本次 SDK 回调，不执行上游脚本。 */
async function deliver(url, callback) {
  url.searchParams.delete('callback');
  const response = await fetch(url, { mode: 'cors', credentials: 'omit', redirect: 'error', cache: 'no-store' });
  if (!response.ok) return Response.error();
  const data = await response.json();
  if (!data || typeof data !== 'object' || Array.isArray(data)) return Response.error();
  const payload = JSON.stringify(JSON.stringify(data));
  return new Response(`self["${callback}"]?.(JSON.parse(${payload}));`, {
    headers: {
      'Content-Type': 'application/javascript; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    },
  });
}

/** 只接受指定接口和高德生成的数字回调名，其他请求不作改写。 */
function handleRequest(event) {
  const request = event.request;
  if (request.method !== 'GET' || request.destination !== 'script') return;
  const url = new URL(request.url);
  if (!endpoints.has(url.origin + url.pathname)) return;
  const callback = url.searchParams.get('callback');
  if (!/^jsonp_\d+_\d+_$/.test(callback)) return;
  event.respondWith(deliver(url, callback).catch(() => Response.error()));
}

self.addEventListener('fetch', handleRequest);

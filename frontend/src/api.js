import axios from 'axios';

const TOKEN = 'bizpilot_token';
export const api = axios.create({ baseURL: '/api/', timeout: 60000 });

export const getToken = () => localStorage.getItem(TOKEN);
export const setToken = (value) => (value ? localStorage.setItem(TOKEN, value) : localStorage.removeItem(TOKEN));

let onExpired = () => {};
export const setExpiredHandler = (handler) => { onExpired = handler; };

api.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.Authorization = `Token ${token}`;
  if (localStorage.getItem('bizpilot_language') === 'ne') config.headers['X-Language'] = 'ne';
  return config;
});
api.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401 && getToken()) {
    setToken(null);
    onExpired();
  }
  return Promise.reject(error);
});

export const list = (data) => (Array.isArray(data) ? data : data?.results || []);

/** Turn any API error into a short readable sentence. */
export function errorText(error) {
  const data = error?.response?.data;
  if (!error?.response) return 'Cannot reach the server. Check that Django is running.';
  if (error.response.status === 429) return 'Too many requests. Please wait a minute and try again.';
  if (typeof data === 'string' || data instanceof Blob) return `Request failed (${error.response.status}).`;
  const flat = (value) => (Array.isArray(value) ? value.map(flat).join(' ') : String(value));
  if (Array.isArray(data)) return flat(data);
  return Object.entries(data || {})
    .map(([key, value]) => (['detail', 'non_field_errors'].includes(key) ? flat(value) : `${label(key)}: ${flat(value)}`))
    .join(' ');
}

/** The fields a failed save complained about, as {field: message}, so forms can mark them. */
export function fieldErrors(error) {
  const data = error?.response?.data;
  if (error?.response?.status !== 400 || !data || typeof data !== 'object' || Array.isArray(data)) return {};
  return Object.fromEntries(Object.entries(data)
    .filter(([key]) => !['detail', 'non_field_errors'].includes(key))
    .map(([key, value]) => [key, [value].flat().join(' ')]));
}

export const label = (key) => String(key).replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase());

export const money = (value) =>
  value === null || value === undefined || value === ''
    ? 'Unavailable'
    : `NPR ${Number(value).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;

export async function download(url, filename) {
  const { data } = await api.get(url, { responseType: 'blob' });
  const href = URL.createObjectURL(data);
  const link = document.createElement('a');
  link.href = href;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const TOKEN_KEY = 'study-print-admin-token';
const PROFILE_KEY = 'study-print-admin-profile';
export class ApiError extends Error {
    constructor(message, status) {
        super(message);
        Object.defineProperty(this, "status", {
            enumerable: true,
            configurable: true,
            writable: true,
            value: void 0
        });
        this.name = 'ApiError';
        this.status = status;
    }
}
export function getToken() {
    return sessionStorage.getItem(TOKEN_KEY);
}
export function getProfile() {
    const value = sessionStorage.getItem(PROFILE_KEY);
    if (!value)
        return null;
    try {
        return JSON.parse(value);
    }
    catch {
        return null;
    }
}
export function saveSession(response) {
    const { access_token, ...profile } = response;
    sessionStorage.setItem(TOKEN_KEY, access_token);
    sessionStorage.setItem(PROFILE_KEY, JSON.stringify(profile));
    return profile;
}
export function clearSession() {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(PROFILE_KEY);
}
export async function apiRequest(path, init = {}) {
    const headers = new Headers(init.headers);
    const token = getToken();
    if (token)
        headers.set('Authorization', `Bearer ${token}`);
    if (init.body && !(init.body instanceof FormData) && !headers.has('Content-Type')) {
        headers.set('Content-Type', 'application/json');
    }
    let response;
    try {
        response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
    }
    catch {
        throw new ApiError(`无法连接后端服务（${API_BASE_URL}），请确认后端已启动。`, 0);
    }
    if (!response.ok) {
        let message = `请求失败（${response.status}）`;
        try {
            const body = await response.json();
            if (typeof body.detail === 'string')
                message = body.detail;
            else if (Array.isArray(body.detail))
                message = body.detail.map((item) => item.msg).filter(Boolean).join('；') || message;
        }
        catch {
            // Keep the HTTP status message when the response is not JSON.
        }
        throw new ApiError(message, response.status);
    }
    if (response.status === 204)
        return undefined;
    return response.json();
}
export async function login(username, password) {
    const response = await apiRequest('/api/v1/admin/login', {
        method: 'POST',
        body: JSON.stringify({ username, password })
    });
    return saveSession(response);
}
export function fetchOverview(days) {
    return apiRequest(`/api/v1/admin/overview?days=${days}`);
}
export function fetchContentStats() {
    return apiRequest('/api/v1/admin/content/stats');
}
export function fetchContentList(params) {
    const query = new URLSearchParams();
    query.set('subject', params.subject);
    query.set('content_type', params.content_type);
    query.set('grade', String(params.grade));
    query.set('semester', params.semester);
    query.set('page', String(params.page));
    query.set('page_size', String(params.page_size));
    if (params.keyword?.trim())
        query.set('keyword', params.keyword.trim());
    if (params.status && params.status !== 'all')
        query.set('status', params.status);
    return apiRequest(`/api/v1/admin/content?${query.toString()}`);
}
export function fetchContentDetail(subject, contentType, id) {
    return apiRequest(`/api/v1/admin/content/${subject}/${contentType}/${id}`);
}
export function updateContent(subject, contentType, id, payload) {
    return apiRequest(`/api/v1/admin/content/${subject}/${contentType}/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(payload)
    });
}
export function deleteContent(subject, contentType, id) {
    return apiRequest(`/api/v1/admin/content/${subject}/${contentType}/${id}`, {
        method: 'DELETE'
    });
}
export function fetchUsers(params) {
    const query = new URLSearchParams();
    query.set('page', String(params.page));
    query.set('page_size', String(params.page_size));
    query.set('sort_by', params.sort_by);
    query.set('sort_order', params.sort_order);
    if (params.keyword?.trim())
        query.set('keyword', params.keyword.trim());
    return apiRequest(`/api/v1/admin/users?${query.toString()}`);
}

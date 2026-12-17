import axios from 'axios';

export const API_BASE = import.meta.env.VITE_API_URL || `${window.location.protocol}//${window.location.hostname}:8000`;

// Interceptor to inject bearer token dynamically
axios.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('trust_fl_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Interceptor to handle 401 Unauthorized globally
axios.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      localStorage.removeItem('trust_fl_token');
      window.dispatchEvent(new Event('auth:unauthorized'));
    }
    return Promise.reject(error);
  }
);

export const api = {
  login: async (username, password) => {
    const res = await axios.post(`${API_BASE}/auth/login`, { username, password });
    if (res.data && res.data.token) {
      localStorage.setItem('trust_fl_token', res.data.token);
    }
    return res.data;
  },

  uploadDataset: async (file, numBanks = 5) => {
    const formData = new FormData();
    if (file) {
      formData.append('file', file);
    }
    formData.append('num_banks', numBanks.toString());
    const res = await axios.post(`${API_BASE}/upload/dataset`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  listBanks: async () => {
    const res = await axios.get(`${API_BASE}/banks/list`);
    return res.data;
  },

  configureBanks: async (config) => {
    const res = await axios.post(`${API_BASE}/banks/configure`, config);
    return res.data;
  },

  getBanksTrustHistory: async () => {
    const res = await axios.get(`${API_BASE}/banks/trust-history`);
    return res.data;
  },

  getBankTrustScore: async (bankId) => {
    const res = await axios.get(`${API_BASE}/bank/${bankId}/trust-score`);
    return res.data;
  },

  trainFederated: async (rounds, method) => {
    const res = await axios.post(`${API_BASE}/train/federated`, { rounds, method });
    return res.data;
  },

  stopTraining: async () => {
    const res = await axios.post(`${API_BASE}/train/stop`);
    return res.data;
  },

  getGlobalAccuracy: async () => {
    const res = await axios.get(`${API_BASE}/model/global-accuracy`);
    return res.data;
  },

  getAllMetrics: async () => {
    const res = await axios.get(`${API_BASE}/metrics/all`);
    return res.data;
  },

  getTrainingStatus: async () => {
    const res = await axios.get(`${API_BASE}/training/status`);
    return res.data;
  },

  predictFraud: async (transaction, modelType) => {
    const res = await axios.post(`${API_BASE}/predict/fraud?model_type=${modelType}`, transaction);
    return res.data;
  },
};

export const getWebSocketUrl = () => {
  const wsProtocol = API_BASE.startsWith('https') ? 'wss' : 'ws';
  const url = API_BASE.replace(/^https?:\/\//, '');
  return `${wsProtocol}://${url}/ws/training`;
};

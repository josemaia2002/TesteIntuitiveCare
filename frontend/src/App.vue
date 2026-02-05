<script setup>
import { ref, onMounted, watch } from 'vue'
import axios from 'axios'
import { Bar } from 'vue-chartjs'
import { Chart as ChartJS, Title, Tooltip, Legend, BarElement, CategoryScale, LinearScale } from 'chart.js'

// Registro dos componentes do Gráfico
ChartJS.register(Title, Tooltip, Legend, BarElement, CategoryScale, LinearScale)

// --- CONFIGURAÇÃO --
const API_URL = '';

  
// --- ESTADO (Variáveis) ---
const operadoras = ref([])
const loading = ref(false)
const busca = ref('')
const page = ref(1)
const totalPages = ref(1)
const showModal = ref(false)
const selectedOperadora = ref(null)
const historicoDespesas = ref([])

// Dados do Gráfico
const chartData = ref({
  labels: [],
  datasets: [{ label: 'Despesas por UF', data: [], backgroundColor: '#42b983' }]
})
const chartOptions = { responsive: true, maintainAspectRatio: false }
const chartLoaded = ref(false)

// --- FUNÇÕES ---

// 1. Buscar Operadoras (Lista e Busca)
const fetchOperadoras = async () => {
  loading.value = true
  try {
    const params = { page: page.value, limit: 10 }
    if (busca.value) params.busca = busca.value

    const res = await axios.get(`${API_URL}/api/operadoras`, { params })
    operadoras.value = res.data.data
    // Cálculo simples de páginas totais baseado no metadata
    totalPages.value = Math.ceil(res.data.metadata.total / 10)
  } catch (error) {
    console.error("Erro ao buscar operadoras:", error)
    alert("Erro ao conectar com a API. Verifique se o backend está rodando.")
  } finally {
    loading.value = false
  }
}

// 2. Buscar Dados para o Gráfico (Estatísticas)
const fetchGrafico = async () => {
  try {
    const res = await axios.get(`${API_URL}/api/estatisticas`)

    const dados = res.data.top_5_operadoras
    chartData.value = {
      labels: dados.map(d => d.razao_social.substring(0, 15) + '...'),
      datasets: [{
        label: 'Total de Despesas (R$)',
        data: dados.map(d => d.total),
        backgroundColor: '#3eaf7c'
      }]
    }
    chartLoaded.value = true
  } catch (error) {
    console.error("Erro no gráfico:", error)
  }
}

// 3. Ver Detalhes (Histórico)
const verDetalhes = async (op) => {
  selectedOperadora.value = op
  showModal.value = true
  try {
    // Remove pontuação do CNPJ para a URL se necessário, ou usa o reg_ans se tiver
    const res = await axios.get(`${API_URL}/api/operadoras/${op.reg_ans}/despesas`)
    historicoDespesas.value = res.data.historico
  } catch (error) {
    console.error(error)
    historicoDespesas.value = []
  }
}

// 4. Paginação e Busca
const mudarPagina = (delta) => {
  if (page.value + delta > 0 && page.value + delta <= totalPages.value) {
    page.value += delta
    fetchOperadoras()
  }
}

const realizarBusca = () => {
  page.value = 1
  fetchOperadoras()
}

// Inicialização
onMounted(() => {
  fetchOperadoras()
  fetchGrafico()
})
</script>

<template>
  <div class="container">
    <header>
      <h1>Dashboard ANS - IntuitiveCare</h1>
    </header>

    <section class="chart-section" v-if="chartLoaded">
      <h2>Top 5 Operadoras por Despesa</h2>
      <div class="chart-wrapper">
        <Bar :data="chartData" :options="chartOptions" />
      </div>
    </section>

    <section class="table-section">
      <div class="controls">
        <input 
          v-model="busca" 
          @keyup.enter="realizarBusca" 
          placeholder="Buscar por Razão Social ou CNPJ..." 
          class="search-input"
        />
        <button @click="realizarBusca" class="btn primary">Buscar</button>
      </div>

      <div v-if="loading" class="loading">Carregando dados...</div>

      <table v-else>
        <thead>
          <tr>
            <th>Reg. ANS</th>
            <th>CNPJ</th>
            <th>Razão Social</th>
            <th>UF</th>
            <th>Ações</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="op in operadoras" :key="op.reg_ans">
            <td>{{ op.reg_ans }}</td>
            <td>{{ op.cnpj }}</td>
            <td>{{ op.razao_social }}</td>
            <td>{{ op.uf }}</td>
            <td>
              <button @click="verDetalhes(op)" class="btn small">Detalhes</button>
            </td>
          </tr>
        </tbody>
      </table>

      <div class="pagination">
        <button @click="mudarPagina(-1)" :disabled="page === 1">Anterior</button>
        <span>Página {{ page }} de {{ totalPages }}</span>
        <button @click="mudarPagina(1)" :disabled="page === totalPages">Próximo</button>
      </div>
    </section>

    <div v-if="showModal" class="modal-overlay" @click.self="showModal = false">
      <div class="modal-content">
        <div class="modal-header">
          <h3>{{ selectedOperadora?.razao_social }}</h3>
          <button @click="showModal = false">×</button>
        </div>
        <div class="modal-body">
          <p><strong>CNPJ:</strong> {{ selectedOperadora?.cnpj }}</p>
          <h4>Histórico de Despesas</h4>
          <ul class="historico-list">
            <li v-for="(hist, index) in historicoDespesas" :key="index">
              <span>{{ hist.trimestre }}º Trimestre / {{ hist.ano }}</span>
              <strong>R$ {{ hist.valor_despesa }}</strong>
            </li>
          </ul>
          <p v-if="historicoDespesas.length === 0">Nenhum registro encontrado.</p>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
:root {
  --primary: #42b983;
  --dark: #2c3e50;
  --light: #f8f9fa;
}

body {
  font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
  margin: 0;
  background-color: #f4f4f4;
  color: var(--dark);
}

.container {
  max-width: 1000px;
  margin: 0 auto;
  padding: 20px;
}

header { text-align: center; margin-bottom: 30px; }

/* Gráfico */
.chart-section {
  background: white;
  padding: 20px;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1);
  margin-bottom: 20px;
}
.chart-wrapper { height: 300px; }

/* Controles e Tabela */
.controls { display: flex; gap: 10px; margin-bottom: 15px; }
.search-input { flex: 1; padding: 10px; border: 1px solid #ddd; border-radius: 4px; }

table { width: 100%; border-collapse: collapse; background: white; border-radius: 8px; overflow: hidden; box-shadow: 0 2px 5px rgba(0,0,0,0.05); }
th, td { padding: 12px; text-align: left; border-bottom: 1px solid #eee; }
th { background-color: var(--dark); color: white; }
tr:hover { background-color: #f1f1f1; }

/* Botões */
.btn { padding: 8px 16px; border: none; border-radius: 4px; cursor: pointer; transition: 0.2s; }
.btn.primary { background-color: var(--primary); color: white; }
.btn.small { background-color: #3498db; color: white; padding: 5px 10px; font-size: 0.9em; }
.btn:disabled { background-color: #ccc; cursor: not-allowed; }

.pagination { display: flex; justify-content: center; align-items: center; gap: 15px; margin-top: 20px; }

/* Modal */
.modal-overlay {
  position: fixed; top: 0; left: 0; width: 100%; height: 100%;
  background: rgba(0,0,0,0.5); display: flex; justify-content: center; align-items: center;
}
.modal-content { background: white; width: 500px; max-width: 90%; border-radius: 8px; padding: 20px; box-shadow: 0 5px 15px rgba(0,0,0,0.3); }
.modal-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px; }
.historico-list { list-style: none; padding: 0; max-height: 200px; overflow-y: auto; }
.historico-list li { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #eee; }
</style>
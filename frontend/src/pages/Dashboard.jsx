import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import api from '../services/api';
import Navbar from '../components/Navbar';
import Input from '../components/Input';
import Button from '../components/Button';
import Table from '../components/Table';
import ChartComponent from '../components/ChartComponent';
import PdfExporter from '../components/PdfExporter';
import { formatDate, formatCurrency } from '../utils/helpers';
import { toast } from 'react-toastify';

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws';

function Dashboard() {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  // State for Admin functionalities
  const [employees, setEmployees] = useState([]);
  const [salarySlips, setSalarySlips] = useState([]);
  const [selectedEmployeeId, setSelectedEmployeeId] = useState('');
  const [selectedEmployeeEmail, setSelectedEmployeeEmail] = useState('');
  const [salaryForm, setSalaryForm] = useState({
    id: null,
    amount: '',
    pay_period_start: '',
    pay_period_end: '',
    notes: ''
  });

  // State for Expense Management (Admin & Employee)
  const [expenses, setExpenses] = useState([]);
  const [expenseForm, setExpenseForm] = useState({
    amount: '',
    description: '',
    date: ''
  });

  // Notifications
  const [notifications, setNotifications] = useState([]);

  // Fetch Data Functions
  const fetchEmployees = useCallback(async () => {
    if (isAdmin) {
      try {
        const response = await api.get('/admin/users');
        setEmployees(response.data.filter(u => u.role === 'employee')); // Only show employees for salary assignment
      } catch (error) {
        toast.error("Failed to fetch employees.");
        console.error("Error fetching employees:", error);
      }
    }
  }, [isAdmin]);

  const fetchSalarySlips = useCallback(async () => {
    try {
      const endpoint = isAdmin ? '/admin/salary-slips' : '/salary-slip';
      const response = await api.get(endpoint);
      setSalarySlips(response.data);
    } catch (error) {
      toast.error("Failed to fetch salary slips.");
      console.error("Error fetching salary slips:", error);
    }
  }, [isAdmin]);

  const fetchExpenses = useCallback(async () => {
    try {
      const endpoint = isAdmin ? '/admin/expenses' : '/expense';
      const response = await api.get(endpoint);
      setExpenses(response.data);
    } catch (error) {
      toast.error("Failed to fetch expenses.");
      console.error("Error fetching expenses:", error);
    }
  }, [isAdmin]);

  useEffect(() => {
    fetchEmployees();
    fetchSalarySlips();
    fetchExpenses();
  }, [fetchEmployees, fetchSalarySlips, fetchExpenses]);

  // WebSocket for Notifications
  useEffect(() => {
    if (user?.id) {
      const ws = new WebSocket(`${WS_URL}/${user.id}`);

      ws.onopen = () => console.log('WebSocket Connected');
      ws.onmessage = (event) => {
        const notification = JSON.parse(event.data);
        setNotifications((prev) => [notification, ...prev]);
        toast.info(notification.message);
      };
      ws.onclose = () => console.log('WebSocket Disconnected');
      ws.onerror = (error) => console.error('WebSocket Error:', error);

      return () => ws.close();
    }
  }, [user?.id]);


  // Salary Slip Handlers (Admin Only)
  const handleSalaryFormChange = (e) => {
    setSalaryForm({ ...salaryForm, [e.target.name]: e.target.value });
  };

  const handleEmployeeSelect = (e) => {
    const empId = e.target.value;
    setSelectedEmployeeId(empId);
    const selectedEmp = employees.find(emp => emp.id === empId);
    setSelectedEmployeeEmail(selectedEmp ? selectedEmp.email : '');
  };

  const handleSalarySubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        employee_id: selectedEmployeeId,
        employee_email: selectedEmployeeEmail,
        amount: parseFloat(salaryForm.amount),
        pay_period_start: salaryForm.pay_period_start,
        pay_period_end: salaryForm.pay_period_end,
        notes: salaryForm.notes
      };

      if (salaryForm.id) {
        await api.put(`/salary-slip/${salaryForm.id}`, payload);
        toast.success("Salary slip updated successfully!");
      } else {
        await api.post('/salary-slip', payload);
        toast.success("Salary slip created successfully!");
      }
      resetSalaryForm();
      fetchSalarySlips();
    } catch (error) {
      toast.error(error.response?.data?.detail || "Failed to save salary slip.");
      console.error("Salary slip submission error:", error);
    }
  };

  const editSalarySlip = (slip) => {
    setSelectedEmployeeId(slip.employee_id);
    setSelectedEmployeeEmail(slip.employee_email);
    setSalaryForm({
      id: slip.id,
      amount: slip.amount,
      pay_period_start: slip.pay_period_start,
      pay_period_end: slip.pay_period_end,
      notes: slip.notes || ''
    });
  };

  const resetSalaryForm = () => {
    setSelectedEmployeeId('');
    setSelectedEmployeeEmail('');
    setSalaryForm({ id: null, amount: '', pay_period_start: '', pay_period_end: '', notes: '' });
  };

  // Expense Handlers (Admin & Employee)
  const handleExpenseFormChange = (e) => {
    setExpenseForm({ ...expenseForm, [e.target.name]: e.target.value });
  };

  const handleExpenseSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        employee_id: user.id,
        employee_email: user.email,
        amount: parseFloat(expenseForm.amount),
        description: expenseForm.description,
        date: expenseForm.date,
      };
      await api.post('/expense', payload);
      toast.success("Expense submitted successfully!");
      setExpenseForm({ amount: '', description: '', date: '' });
      fetchExpenses();
    } catch (error) {
      toast.error(error.response?.data?.detail || "Failed to submit expense.");
      console.error("Expense submission error:", error);
    }
  };

  const handleExpenseStatusChange = async (expenseId, status) => {
    try {
      await api.put(`/admin/expense/${expenseId}/status`, { status });
      toast.success(`Expense ${status} successfully!`);
      fetchExpenses();
    } catch (error) {
      toast.error(error.response?.data?.detail || `Failed to ${status} expense.`);
      console.error("Expense status update error:", error);
    }
  };

  // Chart Data Preparation
  const getSalaryChartData = () => {
    if (!salarySlips.length) return { labels: [], datasets: [] };
    const data = salarySlips.map(s => ({
      label: s.pay_period_end,
      amount: parseFloat(s.amount)
    }));
    return {
      labels: data.map(d => formatDate(d.label)),
      datasets: [{
        label: 'Salary Amount',
        data: data.map(d => d.amount),
        backgroundColor: 'rgba(75, 192, 192, 0.6)',
        borderColor: 'rgba(75, 192, 192, 1)',
        borderWidth: 1,
      }]
    };
  };

  const getExpenseChartData = () => {
    if (!expenses.length) return { labels: [], datasets: [] };
    const data = expenses.map(e => ({
      label: e.date,
      amount: parseFloat(e.amount),
      status: e.status
    }));

    // Group by month/year and status
    const aggregated = data.reduce((acc, curr) => {
        const monthYear = new Date(curr.label).toLocaleString('en-US', { year: 'numeric', month: 'short' });
        if (!acc[monthYear]) {
            acc[monthYear] = { approved: 0, pending: 0, rejected: 0 };
        }
        acc[monthYear][curr.status] += curr.amount;
        return acc;
    }, {});

    const labels = Object.keys(aggregated).sort((a,b) => new Date(a) - new Date(b));

    return {
        labels,
        datasets: [
            {
                label: 'Approved Expenses',
                data: labels.map(l => aggregated[l].approved),
                backgroundColor: 'rgba(75, 192, 192, 0.6)',
                borderColor: 'rgba(75, 192, 192, 1)',
                borderWidth: 1,
            },
            {
                label: 'Pending Expenses',
                data: labels.map(l => aggregated[l].pending),
                backgroundColor: 'rgba(255, 206, 86, 0.6)',
                borderColor: 'rgba(255, 206, 86, 1)',
                borderWidth: 1,
            },
            {
                label: 'Rejected Expenses',
                data: labels.map(l => aggregated[l].rejected),
                backgroundColor: 'rgba(255, 99, 132, 0.6)',
                borderColor: 'rgba(255, 99, 132, 1)',
                borderWidth: 1,
            }
        ]
    };
  };


  return (
    <div className="min-h-screen bg-gray-100">
      <Navbar />
      <div className="container mx-auto p-6">
        <h1 className="text-3xl font-bold text-gray-900 mb-6">
          {isAdmin ? 'Admin Dashboard' : 'Employee Dashboard'}
        </h1>

        {/* Notifications Section */}
        <div className="mb-8 p-4 bg-white rounded-lg shadow">
            <h2 className="text-xl font-semibold mb-4">Recent Notifications</h2>
            {notifications.length === 0 ? (
                <p className="text-gray-500">No new notifications.</p>
            ) : (
                <ul className="space-y-2">
                    {notifications.slice(0, 5).map((notif, index) => ( // Show last 5
                        <li key={index} className="p-3 bg-indigo-50 rounded-md text-indigo-700 text-sm">
                            <span className="font-medium mr-2">{formatDate(notif.timestamp)}:</span>
                            {notif.message}
                        </li>
                    ))}
                </ul>
            )}
        </div>

        {isAdmin ? (
          /* Admin View */
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
              {/* Create/Update Salary Slip Form */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h2 className="text-xl font-semibold mb-4">{salaryForm.id ? 'Update Salary Slip' : 'Create Salary Slip'}</h2>
                <form onSubmit={handleSalarySubmit} className="space-y-4">
                  <div>
                    <label htmlFor="employee_select" className="block text-sm font-medium text-gray-700">
                      Select Employee
                    </label>
                    <select
                      id="employee_select"
                      name="employee_id"
                      value={selectedEmployeeId}
                      onChange={handleEmployeeSelect}
                      required
                      className="mt-1 block w-full pl-3 pr-10 py-2 text-base border-gray-300 focus:outline-none focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm rounded-md"
                    >
                      <option value="">-- Select Employee --</option>
                      {employees.map(emp => (
                        <option key={emp.id} value={emp.id}>{emp.email}</option>
                      ))}
                    </select>
                  </div>
                  <Input
                    label="Amount"
                    name="amount"
                    type="number"
                    value={salaryForm.amount}
                    onChange={handleSalaryFormChange}
                    required
                  />
                  <Input
                    label="Pay Period Start Date"
                    name="pay_period_start"
                    type="date"
                    value={salaryForm.pay_period_start}
                    onChange={handleSalaryFormChange}
                    required
                  />
                  <Input
                    label="Pay Period End Date"
                    name="pay_period_end"
                    type="date"
                    value={salaryForm.pay_period_end}
                    onChange={handleSalaryFormChange}
                    required
                  />
                  <Input
                    label="Notes"
                    name="notes"
                    type="text"
                    value={salaryForm.notes}
                    onChange={handleSalaryFormChange}
                  />
                  <div className="flex space-x-2">
                    <Button type="submit" variant="primary">
                      {salaryForm.id ? 'Update Slip' : 'Create Slip'}
                    </Button>
                    {salaryForm.id && (
                      <Button type="button" onClick={resetSalaryForm} variant="secondary">
                        Cancel Edit
                      </Button>
                    )}
                  </div>
                </form>
              </div>

              {/* Salary Slips Chart */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h2 className="text-xl font-semibold mb-4">Overall Salary Distribution</h2>
                <ChartComponent type="bar" data={getSalaryChartData()} />
              </div>
            </div>

            {/* All Salary Slips Table */}
            <div className="bg-white p-6 rounded-lg shadow mb-8">
              <h2 className="text-xl font-semibold mb-4">All Salary Slips</h2>
              <Table
                headers={['Employee Email', 'Amount', 'Period', 'Created At', 'Actions']}
                data={salarySlips.map(slip => ({
                  id: slip.id,
                  'Employee Email': slip.employee_email,
                  Amount: formatCurrency(slip.amount),
                  Period: `${formatDate(slip.pay_period_start)} - ${formatDate(slip.pay_period_end)}`,
                  'Created At': formatDate(slip.created_at),
                  Actions: (
                    <Button variant="secondary" size="sm" onClick={() => editSalarySlip(slip)}>
                      Edit
                    </Button>
                  )
                }))}
              />
            </div>

            {/* Expense Management Table */}
            <div className="bg-white p-6 rounded-lg shadow mb-8">
              <h2 className="text-xl font-semibold mb-4">Expense Submissions</h2>
              <Table
                headers={['Employee Email', 'Amount', 'Description', 'Date', 'Status', 'Actions']}
                data={expenses.map(exp => ({
                  id: exp.id,
                  'Employee Email': exp.employee_email,
                  Amount: formatCurrency(exp.amount),
                  Description: exp.description,
                  Date: formatDate(exp.date),
                  Status: <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${
                    exp.status === 'approved' ? 'bg-green-100 text-green-800' :
                    exp.status === 'pending' ? 'bg-yellow-100 text-yellow-800' :
                    'bg-red-100 text-red-800'
                  }`}>{exp.status}</span>,
                  Actions: exp.status === 'pending' && (
                    <div className="flex space-x-2">
                      <Button variant="success" size="sm" onClick={() => handleExpenseStatusChange(exp.id, 'approved')}>
                        Approve
                      </Button>
                      <Button variant="danger" size="sm" onClick={() => handleExpenseStatusChange(exp.id, 'rejected')}>
                        Reject
                      </Button>
                    </div>
                  )
                }))}
              />
            </div>

            {/* Overall Expenses Chart */}
            <div className="bg-white p-6 rounded-lg shadow">
              <h2 className="text-xl font-semibold mb-4">Overall Expense History</h2>
              <ChartComponent type="bar" data={getExpenseChartData()} />
            </div>
          </>
        ) : (
          /* Employee View */
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-8">
              {/* Submit Expense Form */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h2 className="text-xl font-semibold mb-4">Submit New Expense</h2>
                <form onSubmit={handleExpenseSubmit} className="space-y-4">
                  <Input
                    label="Amount"
                    name="amount"
                    type="number"
                    value={expenseForm.amount}
                    onChange={handleExpenseFormChange}
                    required
                  />
                  <Input
                    label="Description"
                    name="description"
                    type="text"
                    value={expenseForm.description}
                    onChange={handleExpenseFormChange}
                    required
                  />
                  <Input
                    label="Date"
                    name="date"
                    type="date"
                    value={expenseForm.date}
                    onChange={handleExpenseFormChange}
                    required
                  />
                  <Button type="submit" variant="primary">
                    Submit Expense
                  </Button>
                </form>
              </div>

              {/* Personal Salary History Chart */}
              <div className="bg-white p-6 rounded-lg shadow">
                <h2 className="text-xl font-semibold mb-4">My Salary History</h2>
                <ChartComponent type="line" data={getSalaryChartData()} />
              </div>
            </div>

            {/* My Salary Slips Table */}
            <div className="bg-white p-6 rounded-lg shadow mb-8">
              <h2 className="text-xl font-semibold mb-4">My Salary Slips</h2>
              <Table
                headers={['Amount', 'Period', 'Created At', 'Actions']}
                data={salarySlips.map(slip => ({
                  id: slip.id,
                  Amount: formatCurrency(slip.amount),
                  Period: `${formatDate(slip.pay_period_start)} - ${formatDate(slip.pay_period_end)}`,
                  'Created At': formatDate(slip.created_at),
                  Actions: (
                    <PdfExporter
                      elementId={`salary-slip-${slip.id}`}
                      fileName={`salary-slip-${slip.id}.pdf`}
                    >
                      <Button variant="secondary" size="sm">Download PDF</Button>
                    </PdfExporter>
                  ),
                  _hiddenContent: ( // Content for PDF
                    <div id={`salary-slip-${slip.id}`} className="p-8 bg-white border border-gray-300 rounded-lg">
                      <h1 className="text-2xl font-bold mb-4 text-center">Salary Slip</h1>
                      <div className="grid grid-cols-2 gap-4 mb-6">
                        <div>
                          <p className="font-semibold">Employee:</p>
                          <p>{slip.employee_email}</p>
                        </div>
                        <div>
                          <p className="font-semibold">Slip ID:</p>
                          <p>{slip.id}</p>
                        </div>
                        <div>
                          <p className="font-semibold">Pay Period:</p>
                          <p>{formatDate(slip.pay_period_start)} to {formatDate(slip.pay_period_end)}</p>
                        </div>
                        <div>
                          <p className="font-semibold">Date Issued:</p>
                          <p>{formatDate(slip.created_at)}</p>
                        </div>
                      </div>
                      <div className="border-t border-b border-gray-200 py-4 mb-6">
                        <p className="font-bold text-xl">Net Pay: {formatCurrency(slip.amount)}</p>
                      </div>
                      <div>
                        <p className="font-semibold">Notes:</p>
                        <p>{slip.notes || 'N/A'}</p>
                      </div>
                    </div>
                  )
                }))}
              />
            </div>

            {/* My Expense History Table */}
            <div className="bg-white p-6 rounded-lg shadow mb-8">
              <h2 className="text-xl font-semibold mb-4">My Expense History</h2>
              <Table
                headers={['Amount', 'Description', 'Date', 'Status']}
                data={expenses.map(exp => ({
                  id: exp.id,
                  Amount: formatCurrency(exp.amount),
                  Description: exp.description,
                  Date: formatDate(exp.date),
                  Status: <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${
                    exp.status === 'approved' ? 'bg-green-100 text-green-800' :
                    exp.status === 'pending' ? 'bg-yellow-100 text-yellow-800' :
                    'bg-red-100 text-red-800'
                  }`}>{exp.status}</span>,
                }))}
              />
            </div>

            {/* Personal Expense History Chart */}
            <div className="bg-white p-6 rounded-lg shadow">
              <h2 className="text-xl font-semibold mb-4">My Expense History Chart</h2>
              <ChartComponent type="bar" data={getExpenseChartData()} />
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default Dashboard;
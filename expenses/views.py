from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.contrib import messages
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.db.models import Sum, Q
from django.utils import timezone
from datetime import timedelta
import json

from .models import Expense, Category
from .forms import ExpenseForm, CategoryForm

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Registration successful. Welcome to Expense Tracker!')
            return redirect('dashboard')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})

@login_required
def dashboard(request):
    today = timezone.localtime().date()
    
    # Current week (assuming week starts on Monday)
    start_of_week = today - timedelta(days=today.weekday())
    end_of_week = start_of_week + timedelta(days=6)
    
    # Current month
    start_of_month = today.replace(day=1)
    
    # Current year
    start_of_year = today.replace(month=1, day=1)
    
    user_expenses = Expense.objects.filter(user=request.user)
    
    total_week = user_expenses.filter(date__range=[start_of_week, end_of_week]).aggregate(total=Sum('amount'))['total'] or 0
    total_month = user_expenses.filter(date__gte=start_of_month).aggregate(total=Sum('amount'))['total'] or 0
    total_year = user_expenses.filter(date__gte=start_of_year).aggregate(total=Sum('amount'))['total'] or 0
    total_overall = user_expenses.aggregate(total=Sum('amount'))['total'] or 0
    
    # Data for charts (last 6 months)
    months = []
    monthly_totals = []
    
    for i in range(5, -1, -1):
        target_month = today.month - i
        target_year = today.year
        if target_month <= 0:
            target_month += 12
            target_year -= 1
            
        month_expenses = user_expenses.filter(date__year=target_year, date__month=target_month).aggregate(total=Sum('amount'))['total'] or 0
        import calendar
        months.append(calendar.month_abbr[target_month])
        monthly_totals.append(float(month_expenses))
        
    # Data for category pie chart
    categories = Category.objects.filter(user=request.user)
    cat_names = []
    cat_totals = []
    for cat in categories:
        cat_total = user_expenses.filter(category=cat).aggregate(total=Sum('amount'))['total'] or 0
        if cat_total > 0:
            cat_names.append(cat.name)
            cat_totals.append(float(cat_total))
    
    context = {
        'total_week': total_week,
        'total_month': total_month,
        'total_year': total_year,
        'total_overall': total_overall,
        'recent_expenses': user_expenses.order_by('-date', '-created_at')[:5],
        'months': months,
        'monthly_totals': monthly_totals,
        'cat_names': cat_names,
        'cat_totals': cat_totals,
    }
    return render(request, 'expenses/dashboard.html', context)

class ExpenseListView(LoginRequiredMixin, ListView):
    model = Expense
    template_name = 'expenses/expense_list.html'
    context_object_name = 'expenses'
    paginate_by = 10

    def get_queryset(self):
        return Expense.objects.filter(user=self.request.user).order_by('-date', '-created_at')

class ExpenseCreateView(LoginRequiredMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'expenses/expense_form.html'
    success_url = reverse_lazy('expense-list')

    def get_form_kwargs(self):
        kwargs = super(ExpenseCreateView, self).get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, 'Expense added successfully.')
        return super().form_valid(form)

class ExpenseUpdateView(LoginRequiredMixin, UpdateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'expenses/expense_form.html'
    success_url = reverse_lazy('expense-list')

    def get_queryset(self):
        return Expense.objects.filter(user=self.request.user)

    def get_form_kwargs(self):
        kwargs = super(ExpenseUpdateView, self).get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, 'Expense updated successfully.')
        return super().form_valid(form)

class ExpenseDeleteView(LoginRequiredMixin, DeleteView):
    model = Expense
    template_name = 'expenses/expense_confirm_delete.html'
    success_url = reverse_lazy('expense-list')

    def get_queryset(self):
        return Expense.objects.filter(user=self.request.user)
        
    def delete(self, request, *args, **kwargs):
        messages.success(self.request, 'Expense deleted successfully.')
        return super().delete(request, *args, **kwargs)

class CategoryCreateView(LoginRequiredMixin, CreateView):
    model = Category
    form_class = CategoryForm
    template_name = 'expenses/category_form.html'
    success_url = reverse_lazy('expense-create') # Redirect to add expense after creating category

    def form_valid(self, form):
        form.instance.user = self.request.user
        messages.success(self.request, 'Category created successfully.')
        return super().form_valid(form)

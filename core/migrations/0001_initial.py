import django.contrib.auth.models
from django.db import migrations, models
import django.utils.timezone
from django.conf import settings


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
    ]

    operations = [
        migrations.CreateModel(
            name='User',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('password', models.CharField(max_length=128, verbose_name='password')),
                ('last_login', models.DateTimeField(blank=True, null=True, verbose_name='last login')),
                ('is_superuser', models.BooleanField(default=False, help_text='Designates that this user has all permissions without explicitly assigning them.', verbose_name='superuser status')),
                ('username', models.CharField(error_messages={'unique': 'A user with that username already exists.'}, help_text='Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.', max_length=150, unique=True, verbose_name='username')),
                ('first_name', models.CharField(blank=True, max_length=150, verbose_name='first name')),
                ('last_name', models.CharField(blank=True, max_length=150, verbose_name='last name')),
                ('email', models.EmailField(blank=True, max_length=254, verbose_name='email address')),
                ('is_staff', models.BooleanField(default=False, help_text='Designates whether the user can log into this admin site.', verbose_name='staff status')),
                ('is_active', models.BooleanField(default=True, help_text='Designates whether this user should be treated as active. Unselect this instead of deleting accounts.', verbose_name='active')),
                ('date_joined', models.DateTimeField(default=django.utils.timezone.now, verbose_name='date joined')),
                ('role', models.CharField(choices=[('operator', '操作员'), ('quality_engineer', '质量工程师'), ('responsible_person', '责任人'), ('quality_manager', '质量经理')], default='operator', max_length=50)),
                ('phone', models.CharField(blank=True, max_length=20, null=True)),
                ('department', models.CharField(blank=True, max_length=100, null=True)),
            ],
            options={
                'verbose_name': '用户',
                'verbose_name_plural': '用户',
                'db_table': 'users',
                'abstract': False,
            },
            managers=[
                ('objects', django.contrib.auth.models.UserManager()),
            ],
        ),
        migrations.AddField(
            model_name='user',
            name='groups',
            field=models.ManyToManyField(blank=True, help_text='The groups this user belongs to. A user will get all permissions granted to each of their groups.', related_name='user_set', related_query_name='user', to='auth.Group', verbose_name='groups'),
        ),
        migrations.AddField(
            model_name='user',
            name='user_permissions',
            field=models.ManyToManyField(blank=True, help_text='Specific permissions for this user.', related_name='user_set', related_query_name='user', to='auth.Permission', verbose_name='user permissions'),
        ),
        migrations.CreateModel(
            name='ProductionLine',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=100, unique=True)),
                ('code', models.CharField(max_length=50, unique=True)),
                ('description', models.TextField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': '产线',
                'verbose_name_plural': '产线',
                'db_table': 'production_lines',
            },
        ),
        migrations.CreateModel(
            name='ProductionException',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('exception_no', models.CharField(max_length=50, unique=True, verbose_name='异常编号')),
                ('title', models.CharField(max_length=200, verbose_name='异常标题')),
                ('description', models.TextField(verbose_name='异常描述')),
                ('part_no', models.CharField(blank=True, max_length=100, null=True, verbose_name='零件号')),
                ('part_name', models.CharField(blank=True, max_length=100, null=True, verbose_name='零件名称')),
                ('defect_type', models.CharField(max_length=100, verbose_name='缺陷类型')),
                ('defect_qty', models.IntegerField(default=1, verbose_name='缺陷数量')),
                ('status', models.CharField(choices=[('reported', '已上报'), ('actioning', '整改中'), ('verifying', '验证中'), ('closed', '已关闭')], default='reported', max_length=50, verbose_name='状态')),
                ('reported_at', models.DateTimeField(auto_now_add=True, verbose_name='上报时间')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('production_line', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='core.productionline', verbose_name='产线')),
                ('reported_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='reported_exceptions', to=settings.AUTH_USER_MODEL, verbose_name='上报人')),
            ],
            options={
                'verbose_name': '生产异常',
                'verbose_name_plural': '生产异常',
                'db_table': 'production_exceptions',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='CapaAction',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action_type', models.CharField(choices=[('correction', '遏制措施'), ('corrective_action', '纠正措施'), ('preventive_action', '预防措施')], default='correction', max_length=50, verbose_name='措施类型')),
                ('description', models.TextField(verbose_name='措施描述')),
                ('root_cause', models.TextField(blank=True, null=True, verbose_name='根本原因')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('created_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='created_actions', to=settings.AUTH_USER_MODEL, verbose_name='创建人')),
                ('exception', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='capa_actions', to='core.productionexception', verbose_name='关联异常')),
            ],
            options={
                'verbose_name': 'CAPA措施',
                'verbose_name_plural': 'CAPA措施',
                'db_table': 'capa_actions',
            },
        ),
        migrations.CreateModel(
            name='ActionTask',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=200, verbose_name='任务标题')),
                ('description', models.TextField(verbose_name='任务描述')),
                ('deadline', models.DateTimeField(verbose_name='截止时间')),
                ('status', models.CharField(choices=[('pending', '待执行'), ('in_progress', '执行中'), ('completed', '已完成')], default='pending', max_length=50, verbose_name='状态')),
                ('completed_at', models.DateTimeField(blank=True, null=True, verbose_name='完成时间')),
                ('completion_note', models.TextField(blank=True, null=True, verbose_name='完成说明')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('assigned_to', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='assigned_tasks', to=settings.AUTH_USER_MODEL, verbose_name='责任人')),
                ('capa_action', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='tasks', to='core.capaaction', verbose_name='关联措施')),
                ('exception', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='action_tasks', to='core.productionexception', verbose_name='关联异常')),
            ],
            options={
                'verbose_name': '整改任务',
                'verbose_name_plural': '整改任务',
                'db_table': 'action_tasks',
                'ordering': ['deadline'],
            },
        ),
        migrations.CreateModel(
            name='VerificationRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('result', models.CharField(choices=[('approved', '验证通过'), ('rejected', '验证驳回')], max_length=50, verbose_name='验证结果')),
                ('comment', models.TextField(verbose_name='验证意见')),
                ('verified_at', models.DateTimeField(auto_now_add=True, verbose_name='验证时间')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('exception', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='verifications', to='core.productionexception', verbose_name='关联异常')),
                ('verified_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='verifications', to=settings.AUTH_USER_MODEL, verbose_name='验证人')),
            ],
            options={
                'verbose_name': '验证记录',
                'verbose_name_plural': '验证记录',
                'db_table': 'verification_records',
                'ordering': ['-created_at'],
            },
        ),
        migrations.CreateModel(
            name='FileRecord',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('file_name', models.CharField(max_length=255, verbose_name='文件名')),
                ('mock_url', models.CharField(max_length=500, verbose_name='Mock存储URL')),
                ('file_size', models.IntegerField(default=0, verbose_name='文件大小')),
                ('file_type', models.CharField(blank=True, max_length=100, null=True, verbose_name='文件类型')),
                ('uploaded_at', models.DateTimeField(auto_now_add=True, verbose_name='上传时间')),
                ('exception', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='attachments', to='core.productionexception', verbose_name='关联异常')),
                ('task', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='evidences', to='core.actiontask', verbose_name='关联任务')),
                ('uploaded_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='uploaded_files', to=settings.AUTH_USER_MODEL, verbose_name='上传人')),
            ],
            options={
                'verbose_name': '文件记录',
                'verbose_name_plural': '文件记录',
                'db_table': 'file_records',
            },
        ),
        migrations.CreateModel(
            name='AuditLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(choices=[('create', '创建'), ('update', '更新'), ('status_change', '状态变更'), ('delete', '删除'), ('verify', '验证'), ('close', '关闭')], max_length=50, verbose_name='操作类型')),
                ('model_name', models.CharField(max_length=100, verbose_name='操作对象')),
                ('object_id', models.IntegerField(blank=True, null=True, verbose_name='对象ID')),
                ('old_value', models.TextField(blank=True, null=True, verbose_name='原值')),
                ('new_value', models.TextField(blank=True, null=True, verbose_name='新值')),
                ('detail', models.TextField(blank=True, null=True, verbose_name='详细信息')),
                ('operated_at', models.DateTimeField(auto_now_add=True, verbose_name='操作时间')),
                ('exception', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_logs', to='core.productionexception', verbose_name='关联异常')),
                ('operated_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='audit_logs', to=settings.AUTH_USER_MODEL, verbose_name='操作人')),
            ],
            options={
                'verbose_name': '审计日志',
                'verbose_name_plural': '审计日志',
                'db_table': 'audit_logs',
                'ordering': ['-operated_at'],
            },
        ),
    ]

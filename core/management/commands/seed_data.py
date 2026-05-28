from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from core.models import (
    ProductionLine, ProductionException, CapaAction, 
    ActionTask, FileRecord, AuditLog
)
from core.services import ExceptionService, TaskService, MockFileProvider, AuditService

User = get_user_model()


class Command(BaseCommand):
    help = 'Seed initial data for CAPA system'

    def handle(self, *args, **options):
        self.stdout.write('Seeding production lines...')
        self.seed_production_lines()
        
        self.stdout.write('Seeding users...')
        self.seed_users()
        
        self.stdout.write('Seeding sample exceptions (for demonstration)...')
        self.seed_sample_exceptions()
        
        self.stdout.write(self.style.SUCCESS('Data seeding completed successfully!'))
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write(self.style.SUCCESS('Test Accounts:'))
        self.stdout.write(self.style.SUCCESS('  - Operator: operator1 / 123456'))
        self.stdout.write(self.style.SUCCESS('  - Quality Engineer: qe1 / 123456'))
        self.stdout.write(self.style.SUCCESS('  - Responsible Person: resp1 / 123456'))
        self.stdout.write(self.style.SUCCESS('  - Quality Manager: qm1 / 123456'))
        self.stdout.write(self.style.SUCCESS('  - Admin: admin / admin123'))
        self.stdout.write(self.style.SUCCESS('=' * 60))

    def seed_production_lines(self):
        lines = [
            {'name': '总装线A', 'code': 'ASSEMBLY-A', 'description': '汽车总装生产线A'},
            {'name': '总装线B', 'code': 'ASSEMBLY-B', 'description': '汽车总装生产线B'},
            {'name': '焊接线', 'code': 'WELDING', 'description': '车身焊接生产线'},
            {'name': '涂装线', 'code': 'PAINT', 'description': '车身涂装生产线'},
            {'name': '冲压线', 'code': 'STAMPING', 'description': '钣金冲压生产线'},
            {'name': '机加线', 'code': 'MACHINING', 'description': '零部件机加工生产线'},
        ]
        
        for line_data in lines:
            ProductionLine.objects.get_or_create(
                code=line_data['code'],
                defaults=line_data
            )
            self.stdout.write(f'  - {line_data["name"]}')

    def seed_users(self):
        users = [
            {
                'username': 'admin',
                'password': 'admin123',
                'email': 'admin@capa.com',
                'first_name': '系统',
                'last_name': '管理员',
                'role': 'quality_manager',
                'is_staff': True,
                'is_superuser': True,
                'phone': '13800000000',
                'department': 'IT部'
            },
            {
                'username': 'operator1',
                'password': '123456',
                'email': 'operator1@capa.com',
                'first_name': '张',
                'last_name': '操作',
                'role': 'operator',
                'phone': '13800000001',
                'department': '生产一部'
            },
            {
                'username': 'operator2',
                'password': '123456',
                'email': 'operator2@capa.com',
                'first_name': '李',
                'last_name': '工人',
                'role': 'operator',
                'phone': '13800000002',
                'department': '生产二部'
            },
            {
                'username': 'qe1',
                'password': '123456',
                'email': 'qe1@capa.com',
                'first_name': '王',
                'last_name': '质量',
                'role': 'quality_engineer',
                'phone': '13800000010',
                'department': '质量部'
            },
            {
                'username': 'qe2',
                'password': '123456',
                'email': 'qe2@capa.com',
                'first_name': '赵',
                'last_name': '工程师',
                'role': 'quality_engineer',
                'phone': '13800000011',
                'department': '质量部'
            },
            {
                'username': 'resp1',
                'password': '123456',
                'email': 'resp1@capa.com',
                'first_name': '孙',
                'last_name': '责任',
                'role': 'responsible_person',
                'phone': '13800000020',
                'department': '技术部'
            },
            {
                'username': 'resp2',
                'password': '123456',
                'email': 'resp2@capa.com',
                'first_name': '周',
                'last_name': '主管',
                'role': 'responsible_person',
                'phone': '13800000021',
                'department': '生产部'
            },
            {
                'username': 'qm1',
                'password': '123456',
                'email': 'qm1@capa.com',
                'first_name': '吴',
                'last_name': '经理',
                'role': 'quality_manager',
                'phone': '13800000030',
                'department': '质量部'
            },
        ]
        
        for user_data in users:
            password = user_data.pop('password')
            user, created = User.objects.get_or_create(
                username=user_data['username'],
                defaults=user_data
            )
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(f'  - Created user: {user.username} ({user.get_role_display()})')
            else:
                self.stdout.write(f'  - User exists: {user.username}')

    def seed_sample_exceptions(self):
        if ProductionException.objects.count() > 0:
            self.stdout.write('  - Sample exceptions already exist, skipping...')
            return
            
        operator1 = User.objects.get(username='operator1')
        qe1 = User.objects.get(username='qe1')
        resp1 = User.objects.get(username='resp1')
        qm1 = User.objects.get(username='qm1')
        assembly_a = ProductionLine.objects.get(code='ASSEMBLY-A')
        welding = ProductionLine.objects.get(code='WELDING')
        machining = ProductionLine.objects.get(code='MACHINING')
        
        # 1. 已上报状态异常（等待启动整改）
        self.stdout.write('  - Creating "reported" status exception...')
        exception_reported = ExceptionService.report_exception(
            title='左前车门密封条安装尺寸超差',
            description='总装线A工位32发现左前车门密封条安装后超出尺寸公差范围，超出0.8mm，可能导致车门密封不良产生风噪。',
            production_line=assembly_a,
            defect_type='dimension',
            reported_by=operator1,
            part_no='51721-TCA-A01',
            part_name='左前车门密封条',
            defect_qty=3
        )
        self.stdout.write(f'    Created: {exception_reported.exception_no} - reported')
        
        # 2. 整改中状态异常（需要创建CAPA措施和任务）
        self.stdout.write('  - Creating "actioning" status exception...')
        exception_actioning = ExceptionService.report_exception(
            title='焊接点虚焊缺陷',
            description='焊接线工位15发现后地板纵梁与横梁连接点存在虚焊现象，敲检有异响，存在安全隐患。',
            production_line=welding,
            defect_type='welding',
            reported_by=operator1,
            part_no='65100-TBA-A00',
            part_name='后地板总成',
            defect_qty=5
        )
        exception_actioning = ExceptionService.start_actioning(exception_actioning, qe1)
        
        # 为整改中异常创建CAPA措施
        capa_action1 = CapaAction.objects.create(
            exception=exception_actioning,
            action_type='correction',
            description='立即对已发现的5件产品进行返工处理，确保焊接质量达标',
            root_cause='初步分析：焊接机器人参数偏移，导致焊接电流不稳定',
            created_by=qe1
        )
        self.stdout.write(f'    Created: {exception_actioning.exception_no} - actioning with CAPA action')
        
        # 为CAPA措施创建整改任务
        task1 = TaskService.create_task(
            capa_action=capa_action1,
            title='返工处理已发现的5件虚焊产品',
            description='对工位15已标记的5件后地板总成进行拆检和重新焊接，确保每一个焊接点都符合质量要求',
            deadline=timezone.now() + timedelta(days=1),
            assigned_to=resp1,
            created_by=qe1
        )
        self.stdout.write(f'    Created task: {task1.title}')
        
        # 3. 整改中状态异常（已有任务，部分完成，部分有证据）
        self.stdout.write('  - Creating "actioning" status exception with tasks...')
        exception_actioning2 = ExceptionService.report_exception(
            title='机加工零件表面粗糙度超标',
            description='机加线工位8发现转向节零件表面粗糙度超出图纸要求，Ra值为6.3（要求≤3.2），影响装配精度。',
            production_line=machining,
            defect_type='surface',
            reported_by=operator1,
            part_no='51211-TLA-A01',
            part_name='左转向节',
            defect_qty=12
        )
        exception_actioning2 = ExceptionService.start_actioning(exception_actioning2, qe1)
        
        # 创建CAPA措施
        capa_action2 = CapaAction.objects.create(
            exception=exception_actioning2,
            action_type='corrective_action',
            description='分析表面粗糙度超标的根本原因并制定长期改进措施',
            root_cause='刀具磨损严重，进给速度参数不合理',
            created_by=qe1
        )
        capa_action3 = CapaAction.objects.create(
            exception=exception_actioning2,
            action_type='correction',
            description='对已生产的不合格品进行隔离和返工',
            root_cause='生产过程中未及时检测',
            created_by=qe1
        )
        
        # 创建任务1 - 已完成且有证据
        task2 = TaskService.create_task(
            capa_action=capa_action3,
            title='隔离12件不合格品',
            description='将不合格品移至不合格品区，做好标识，防止混流',
            deadline=timezone.now() - timedelta(hours=1),
            assigned_to=resp1,
            created_by=qe1
        )
        task2 = TaskService.complete_task(task2, resp1, '已完成隔离，12件不合格品已移入红箱')
        
        # 为完成的任务添加证据
        file1 = MockFileProvider.create_file_record(
            file_name='不合格品隔离照片_20260501.jpg',
            file_size=2048000,
            file_type='image/jpeg',
            uploaded_by=resp1,
            task=task2
        )
        self.stdout.write(f'    Created task with evidence: {task2.title}')
        
        # 创建任务2 - 已完成但无证据（测试验证规则）
        task3 = TaskService.create_task(
            capa_action=capa_action2,
            title='分析刀具磨损原因',
            description='检查刀具使用寿命记录，分析磨损过快的原因',
            deadline=timezone.now() + timedelta(hours=4),
            assigned_to=resp1,
            created_by=qe1
        )
        task3 = TaskService.complete_task(task3, resp1, '已分析：刀具实际使用寿命为8小时，设计寿命为12小时，需要调整参数')
        self.stdout.write(f'    Created task without evidence: {task3.title}')
        
        # 创建任务3 - 待完成
        task4 = TaskService.create_task(
            capa_action=capa_action2,
            title='调整加工参数并验证',
            description='降低进给速度，增加冷却液流量，试加工5件并检测表面粗糙度',
            deadline=timezone.now() + timedelta(days=2),
            assigned_to=resp1,
            created_by=qe1
        )
        self.stdout.write(f'    Created pending task: {task4.title}')
        
        # 4. 验证中状态异常（已完成所有任务，有证据，等待验证）
        self.stdout.write('  - Creating "verifying" status exception...')
        exception_verifying = ExceptionService.report_exception(
            title='涂装漆面流挂缺陷',
            description='涂装线工位22发现左前车门内板存在漆面流挂缺陷，影响外观质量，需要返工处理。',
            production_line=ProductionLine.objects.get(code='PAINT'),
            defect_type='paint',
            reported_by=operator1,
            part_no='67050-TLA-A00ZZ',
            part_name='左前车门内板',
            defect_qty=2
        )
        exception_verifying = ExceptionService.start_actioning(exception_verifying, qe1)
        
        # 创建CAPA措施
        capa_action4 = CapaAction.objects.create(
            exception=exception_verifying,
            action_type='correction',
            description='对流挂缺陷进行返工处理',
            root_cause='喷枪距离过近，喷涂量过大',
            created_by=qe1
        )
        
        # 创建任务并完成
        task5 = TaskService.create_task(
            capa_action=capa_action4,
            title='返工2件流挂缺陷产品',
            description='对缺陷部位进行打磨、补漆、抛光处理，确保漆面质量达标',
            deadline=timezone.now() - timedelta(days=1),
            assigned_to=resp1,
            created_by=qe1
        )
        task5 = TaskService.complete_task(task5, resp1, '已完成返工，2件产品漆面质量经检验合格')
        
        # 添加证据
        file2 = MockFileProvider.create_file_record(
            file_name='返工后照片_20260501.jpg',
            file_size=1536000,
            file_type='image/jpeg',
            uploaded_by=resp1,
            task=task5
        )
        file3 = MockFileProvider.create_file_record(
            file_name='质量检验报告.pdf',
            file_size=512000,
            file_type='application/pdf',
            uploaded_by=resp1,
            task=task5
        )
        
        # 提交验证
        exception_verifying = ExceptionService.submit_for_verification(exception_verifying, qe1)
        self.stdout.write(f'    Created: {exception_verifying.exception_no} - verifying (ready for validation)')
        
        # 5. 已关闭状态异常（完整闭环示例）
        self.stdout.write('  - Creating "closed" status exception (full cycle demo)...')
        exception_closed = ExceptionService.report_exception(
            title='冲压件毛刺超标',
            description='冲压线工位12发现前围板零件边缘毛刺超出0.15mm（要求≤0.05mm），可能导致装配时划伤手和密封不良。',
            production_line=ProductionLine.objects.get(code='STAMPING'),
            defect_type='burr',
            reported_by=operator1,
            part_no='61100-TLA-A00',
            part_name='前围板总成',
            defect_qty=8
        )
        exception_closed = ExceptionService.start_actioning(exception_closed, qe1)
        
        # 创建CAPA措施
        capa_action5 = CapaAction.objects.create(
            exception=exception_closed,
            action_type='correction',
            description='对8件产品进行去毛刺处理',
            root_cause='冲模刃口磨损',
            created_by=qe1
        )
        capa_action6 = CapaAction.objects.create(
            exception=exception_closed,
            action_type='corrective_action',
            description='刃口返修并建立预防性维护计划',
            root_cause='未按计划进行刃口维护',
            created_by=qe1
        )
        
        # 创建任务并完成
        task6 = TaskService.create_task(
            capa_action=capa_action5,
            title='去毛刺返工',
            description='使用砂带机对8件产品边缘进行手工去毛刺处理，确保符合要求',
            deadline=timezone.now() - timedelta(days=2),
            assigned_to=resp1,
            created_by=qe1
        )
        task6 = TaskService.complete_task(task6, resp1, '已完成8件产品去毛刺，经检验全部合格')
        file4 = MockFileProvider.create_file_record(
            file_name='去毛刺前后对比照片.jpg',
            file_size=3072000,
            file_type='image/jpeg',
            uploaded_by=resp1,
            task=task6
        )
        
        task7 = TaskService.create_task(
            capa_action=capa_action6,
            title='刃口返修',
            description='对前围板冲模刃口进行重新研磨处理，恢复锋利度',
            deadline=timezone.now() - timedelta(days=1),
            assigned_to=resp1,
            created_by=qe1
        )
        task7 = TaskService.complete_task(task7, resp1, '已完成刃口返修，试切样品边缘光滑无毛刺')
        file5 = MockFileProvider.create_file_record(
            file_name='刃口返修报告.docx',
            file_size=1024000,
            file_type='application/docx',
            uploaded_by=resp1,
            task=task7
        )
        file6 = MockFileProvider.create_file_record(
            file_name='试切样品检验照片.jpg',
            file_size=2048000,
            file_type='image/jpeg',
            uploaded_by=resp1,
            task=task7
        )
        
        # 提交验证并关闭
        exception_closed = ExceptionService.submit_for_verification(exception_closed, qe1)
        exception_closed = ExceptionService.close_exception(
            exception_closed, qm1, 
            '整改措施有效，所有任务均已完成且有充分证据支持。冲压件毛刺问题已得到根本解决，同意关闭。'
        )
        self.stdout.write(f'    Created: {exception_closed.exception_no} - closed (full cycle completed)')
        
        self.stdout.write(self.style.SUCCESS('  Sample exceptions created successfully!'))
        self.stdout.write('  Summary:')
        self.stdout.write(f'    - reported: {exception_reported.exception_no}')
        self.stdout.write(f'    - actioning: {exception_actioning.exception_no} (with CAPA, task without evidence)')
        self.stdout.write(f'    - actioning: {exception_actioning2.exception_no} (with tasks - for testing no-evidence rule)')
        self.stdout.write(f'    - verifying: {exception_verifying.exception_no} (all tasks done with evidence)')
        self.stdout.write(f'    - closed: {exception_closed.exception_no} (full cycle completed)')

import json
from django.contrib.auth.models import User
from django.test import Client, TestCase
from .models import Announcement, ContactSettings, CreatorSupport, Event, NavigationTab, Profile, RateLimit, Task

class CoreFlowTests(TestCase):
    def setUp(self):
        self.owner=User.objects.create_user(username='autor@example.org',email='autor@example.org',password='bezpieczne-haslo-123')
        Profile.objects.create(user=self.owner,display_name='Autor')
        self.other=User.objects.create_user(username='drugi@example.org',email='drugi@example.org',password='bezpieczne-haslo-456')
        Profile.objects.create(user=self.other,display_name='Drugi')
        self.client=Client(enforce_csrf_checks=True)
        self.client.get('/api/bootstrap')
        self.token=self.client.cookies['csrftoken'].value
    def post(self,url,data,client=None,method='post'):
        c=client or self.client
        return getattr(c,method)(url,data=json.dumps(data),content_type='application/json',HTTP_X_CSRFTOKEN=c.cookies['csrftoken'].value)
    def test_event_counts_are_not_limited_by_feed_page_size(self):
        from datetime import timedelta
        from django.utils import timezone
        now=timezone.now()
        for number in range(61):
            Event.objects.create(creator=self.owner,title=f'Nadchodzące {number}',description='Opis',starts_at=now+timedelta(days=number+1),place='Sala')
        for number in range(2):
            Event.objects.create(creator=self.owner,title=f'Minione {number}',description='Opis',starts_at=now-timedelta(days=number+2),place='Sala')
        counts=self.client.get('/api/events/counts').json()
        first_page=self.client.get('/api/events?scope=upcoming').json()
        second_page=self.client.get('/api/events?scope=upcoming&offset=60').json()
        self.assertEqual(counts,{'upcoming':61,'past':2})
        self.assertEqual(len(first_page),60)
        self.assertEqual(len(second_page),1)
    def test_calendar_returns_past_and_upcoming_events_for_selected_month(self):
        from datetime import datetime,timedelta
        from django.utils import timezone
        today=timezone.localdate()
        first=datetime(today.year,today.month,1)
        if today.month==12: following=datetime(today.year+1,1,1)
        else: following=datetime(today.year,today.month+1,1)
        start=timezone.make_aware(first,timezone.get_current_timezone())
        end=timezone.make_aware(following,timezone.get_current_timezone())
        before=Event.objects.create(creator=self.owner,title='Poprzedni miesiąc',description='Opis',starts_at=start-timedelta(minutes=1),place='Sala')
        first_event=Event.objects.create(creator=self.owner,title='Początek miesiąca',description='Opis',starts_at=start,place='Sala')
        future_event=Event.objects.create(creator=self.owner,title='Koniec miesiąca',description='Opis',starts_at=end-timedelta(minutes=1),place='Sala')
        after=Event.objects.create(creator=self.owner,title='Następny miesiąc',description='Opis',starts_at=end,place='Sala')
        result=self.client.get(f'/api/events/calendar?month={today:%Y-%m}')
        self.assertEqual(result.status_code,200)
        events=result.json()
        self.assertEqual([item['id'] for item in events],[first_event.id,future_event.id])
        self.assertIn('archived',events[0])
        self.assertNotIn(before.id,[item['id'] for item in events])
        self.assertNotIn(after.id,[item['id'] for item in events])
    def test_calendar_rejects_invalid_month(self):
        self.assertEqual(self.client.get('/api/events/calendar?month=2026-13').status_code,400)
        self.assertEqual(self.client.get('/api/events/calendar?month=2026').status_code,400)
    def test_account_event_guest_signup_and_shared_task(self):
        self.client.force_login(self.owner)
        from datetime import timedelta
        from django.utils import timezone
        event=self.post('/api/events',{'title':'Spotkanie','description':'Wspólny czas','topicSummary':'Rozmowa o wspólnocie.','startsAt':(timezone.now()+timedelta(days=2)).isoformat(),'place':'Sala'}).json()
        self.assertEqual(event['topicSummary'],'Rozmowa o wspólnocie.')
        pk=event['id']
        tasks=self.post(f'/api/events/{pk}/tasks',{'tasks':[{'title':'Przygotuj salę'}]},method='put').json()['tasks']
        guest=Client(enforce_csrf_checks=True);guest.get('/api/bootstrap')
        signup=self.post(f'/api/events/{pk}/signup',{'anonymous':True},guest).json()
        self.assertEqual(signup['signupCount'],1)
        self.assertTrue(signup['signedUp'])
        self.assertEqual(self.client.get(f'/api/events/{pk}').json()['participants'],['Anonimowy uczestnik'])
        self.client.force_login(self.other)
        self.assertEqual(self.post(f'/api/events/{pk}',{'title':'Zmienione'},method='patch').status_code,403)
        self.assertEqual(self.post(f'/api/events/{pk}',{},method='delete').status_code,403)
        self.assertEqual(self.post(f'/api/tasks/{tasks[0]["id"]}/claim',{}).status_code,200)
        self.client.force_login(self.owner)
        self.assertEqual(len(self.post(f'/api/tasks/{tasks[0]["id"]}/claim',{}).json()['tasks'][0]['people']),2)
    def test_moderator_removes_foreign_announcement_without_editing(self):
        a=Announcement.objects.create(creator=self.owner,body='Komunikat')
        self.other.is_staff=True;self.other.save()
        self.client.force_login(self.other)
        self.assertEqual(self.post(f'/api/announcements/{a.id}',{'body':'Zmienione'},method='patch').status_code,403)
        self.assertEqual(self.post(f'/api/announcements/{a.id}',{},method='delete').status_code,200)
        self.assertEqual(self.owner.notices.count(),1)
    def test_registration_and_presence_window(self):
        from datetime import timedelta
        from django.utils import timezone
        visitor=Client(enforce_csrf_checks=True);visitor.get('/api/bootstrap')
        result=self.post('/api/auth/register',{'email':'nowy@example.org','name':'Nowy','password':'Dobre-Haslo-876543'},visitor)
        self.assertEqual(result.status_code,201)
        self.assertEqual(result.json()['user']['name'],'Nowy')
        e=Event.objects.create(creator=self.owner,title='Jutro',description='Opis',starts_at=timezone.now()+timedelta(hours=2),place='Sala')
        guest=Client(enforce_csrf_checks=True);guest.get('/api/bootstrap')
        self.assertEqual(self.post(f'/api/events/{e.pk}/presence',{},guest).status_code,403)
        self.assertEqual(self.post(f'/api/events/{e.pk}/signup',{'anonymous':True},guest).status_code,200)
        self.assertEqual(self.post(f'/api/events/{e.pk}/presence',{},guest).status_code,200)
        self.assertTrue(guest.get(f'/api/events/{e.pk}').json()['presenceConfirmed'])
        self.assertEqual(self.post(f'/api/events/{e.pk}/presence',{},guest,method='delete').status_code,200)
        self.assertFalse(guest.get(f'/api/events/{e.pk}').json()['presenceConfirmed'])
        self.assertEqual(self.post(f'/api/events/{e.pk}/presence',{},guest).status_code,200)
        cancelled=self.post(f'/api/events/{e.pk}/signup',{},guest,method='delete').json()
        self.assertFalse(cancelled['signedUp'])
        self.assertFalse(cancelled['presenceConfirmed'])
    def test_admin_cannot_edit_foreign_content(self):
        from django.contrib import admin
        from django.test import RequestFactory
        from .admin import EventAdmin, AnnouncementAdmin
        e=Event.objects.create(creator=self.owner,title='Cudze',description='Opis',starts_at=__import__('django').utils.timezone.now(),place='Sala')
        a=Announcement.objects.create(creator=self.owner,body='Cudze')
        self.other.is_staff=True;self.other.is_superuser=True;self.other.save()
        request=RequestFactory().get('/admin/');request.user=self.other
        self.assertFalse(EventAdmin(Event,admin.site).has_change_permission(request,e))
        self.assertFalse(EventAdmin(Event,admin.site).has_delete_permission(request,e))
        self.assertNotIn('image',EventAdmin(Event,admin.site).get_fields(request,e))
        self.assertFalse(AnnouncementAdmin(Announcement,admin.site).has_change_permission(request,a))
        self.assertTrue(AnnouncementAdmin(Announcement,admin.site).has_delete_permission(request,a))
    def test_csrf_required(self):
        self.client.force_login(self.owner)
        response=self.client.post('/api/events',data='{}',content_type='application/json')
        self.assertEqual(response.status_code,403)

    def test_support_tab_visibility_can_be_changed_from_admin_list(self):
        from django.contrib import admin
        from django.test import RequestFactory
        from .admin import CreatorSupportAdmin
        support=CreatorSupport.objects.order_by('pk').first()
        self.assertIsNotNone(support)
        self.assertTrue(self.client.get('/api/bootstrap').json()['navigation']['support'])
        admin_user=User.objects.create_superuser(username='admin-wsparcia',password='Bezpieczne-Haslo-123')
        request=RequestFactory().get('/admin/core/creatorsupport/')
        request.user=admin_user
        model_admin=CreatorSupportAdmin(CreatorSupport,admin.site)
        self.assertIn('visible',model_admin.list_editable)
        admin_client=Client()
        admin_client.force_login(admin_user)
        admin_page=admin_client.get('/admin/core/creatorsupport/')
        self.assertEqual(admin_page.status_code,200)
        self.assertContains(admin_page,'name="form-0-visible"')
        support.visible=False
        support.save()
        self.assertFalse(self.client.get('/api/bootstrap').json()['navigation']['support'])

    def test_each_navigation_tab_has_an_admin_checkbox_and_hides_only_its_link(self):
        from django.contrib import admin
        from django.test import RequestFactory
        from .admin import ContactSettingsAdmin, NavigationTabAdmin
        admin_user=User.objects.create_superuser(username='admin-zakladek',password='Bezpieczne-Haslo-123')
        admin_client=Client()
        admin_client.force_login(admin_user)
        index=admin_client.get('/admin/')
        self.assertContains(index, 'Kontakt')
        self.assertContains(index, 'Wsparcie')
        self.assertContains(index, '/admin/core/contactsettings/add/')
        self.assertContains(index, '/admin/core/contactsettings/')
        self.assertContains(index, '/admin/core/creatorsupport/add/')
        self.assertContains(index, '/admin/core/creatorsupport/')
        contact_admin=ContactSettingsAdmin(ContactSettings,admin.site)
        navigation_admin=NavigationTabAdmin(NavigationTab,admin.site)
        self.assertIn('visible', contact_admin.list_editable)
        self.assertIn('visible', navigation_admin.list_editable)
        self.assertContains(admin_client.get('/admin/core/contactsettings/'), 'name="form-0-visible"')
        self.assertContains(admin_client.get('/admin/core/navigationtab/'), 'name="form-0-visible"')
        contact=ContactSettings.objects.first()
        contact.visible=False
        contact.save()
        events_tab=NavigationTab.objects.get(key='events')
        events_tab.visible=False
        events_tab.save()
        navigation=self.client.get('/api/bootstrap').json()['navigation']
        self.assertFalse(navigation['contact'])
        self.assertFalse(navigation['events'])
        self.assertTrue(navigation['support'])
        self.assertTrue(navigation['home'])

    def test_superuser_can_manage_app_settings_but_not_other_peoples_content(self):
        event=Event.objects.create(creator=self.owner,title='Cudze spotkanie',description='Opis',starts_at=__import__('django').utils.timezone.now(),place='Sala')
        announcement=Announcement.objects.create(creator=self.owner,body='Cudze ogłoszenie')
        admin_user=User.objects.create_superuser(username='admin-ustawien',password='Bezpieczne-Haslo-123')
        self.client.force_login(admin_user)
        self.assertEqual(self.client.get('/api/admin/settings').status_code,200)
        settings_payload={
            'contact':{'visible':True,'name':'Sekretariat','email':'kontakt@example.org','phone':'123456789','address':'Ulica 1'},
            'payment':{'name':'Wspólnota','address':'Ulica 2','phone':'','account':''},
            'support':{'visible':True,'name':'Wspólnota','address':'Ulica 2','phone':'','account':''},
            'navigation':{'home':True,'announcements':True,'events':True,'finance':True,'tasks':True,'contact':False,'support':True},
        }
        result=self.post('/api/admin/settings',settings_payload,method='patch')
        self.assertEqual(result.status_code,200,result.content)
        bootstrap=self.client.get('/api/bootstrap').json()
        self.assertEqual(bootstrap['contactDetails']['email'],'kontakt@example.org')
        self.assertFalse(bootstrap['navigation']['contact'])
        self.assertEqual(bootstrap['payment']['name'],'Wspólnota')
        settings_payload['navigation']['songs']=False
        self.assertEqual(self.post('/api/admin/settings',settings_payload,method='patch').status_code,200)
        self.assertFalse(self.client.get('/api/bootstrap').json()['navigation']['songs'])
        from unittest.mock import patch
        with patch.dict('os.environ',{'CONTACT_TO_EMAIL':''}), patch('core.views.EmailMessage') as mail:
            self.assertEqual(self.post('/api/contact',{'reply':'nadawca@example.org','subject':'Pytanie','message':'Treść'}).status_code,200)
            self.assertEqual(mail.call_args.args[3],['kontakt@example.org'])
        self.assertEqual(self.post(f'/api/events/{event.pk}',{'title':'Zmiana superusera'},method='patch').status_code,403)
        self.assertEqual(self.post(f'/api/announcements/{announcement.pk}',{'body':'Zmiana superusera'},method='patch').status_code,403)

    def test_non_superuser_cannot_read_or_change_app_settings(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get('/api/admin/settings').status_code,403)
        result=self.post('/api/admin/settings',{},method='patch')
        self.assertEqual(result.status_code,403)

    def test_auth_limits_and_malformed_input(self):
        url='/api/auth/login'
        self.assertEqual(self.post(url,{'email':self.owner.email,'password':['wrong']}).status_code,400)
        for _ in range(10):
            self.assertEqual(self.post(url,{'email':self.owner.email,'password':'wrong'}).status_code,401)
        self.assertEqual(self.post(url,{'email':self.owner.email,'password':'bezpieczne-haslo-123'}).status_code,429)
        from django.utils import timezone
        from datetime import timedelta
        RateLimit.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.post(url,{'email':self.owner.email,'password':'bezpieczne-haslo-123'}).status_code,200)

    def test_invalid_task_ids_do_not_break_or_replace_other_tasks(self):
        from django.utils import timezone
        e=Event.objects.create(creator=self.owner,title='Spotkanie',description='Opis',starts_at=timezone.now(),place='Sala')
        t=Task.objects.create(event=e,title='Stare zadanie')
        self.client.force_login(self.owner)
        url=f'/api/events/{e.pk}/tasks'
        for item in ({'id':[t.pk],'title':'Zmienione'},{'id':True,'title':'Zmienione'}):
            self.assertEqual(self.post(url,{'tasks':[item]},method='put').status_code,400)
        self.assertEqual(self.post(url,{'tasks':[{'id':t.pk,'title':'A'},{'id':t.pk,'title':'B'}]},method='put').status_code,400)
        self.assertEqual(Task.objects.get(pk=t.pk).title,'Stare zadanie')

    def test_image_is_reencoded_with_safe_extension(self):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from django.utils import timezone
        import tempfile
        e=Event.objects.create(creator=self.owner,title='Spotkanie',description='Opis',starts_at=timezone.now(),place='Sala')
        self.client.force_login(self.owner)
        source=BytesIO()
        Image.new('RGB',(16,16),'red').save(source,'JPEG')
        upload=SimpleUploadedFile('falszywe.html',source.getvalue()+b'<script>alert(1)</script>',content_type='image/jpeg')
        with tempfile.TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            response=self.client.post(f'/api/events/{e.pk}/image',{'image':upload},HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)
            self.assertEqual(response.status_code,200,response.content)
            e.refresh_from_db()
            self.assertTrue(e.image.name.endswith('.jpg'))
            with e.image.open('rb') as stored:
                self.assertNotIn(b'<script>',stored.read())
            missing=self.client.post(f'/api/events/{e.pk}/image',{},HTTP_X_CSRFTOKEN=self.token)
            self.assertEqual(missing.status_code,400)
            e.refresh_from_db()
            self.assertTrue(e.image.name.endswith('.jpg'))

    def test_admin_login_is_limited_and_api_does_not_cache_private_data(self):
        for _ in range(15):
            response=self.client.post('/admin/login/',{'username':'nieistniejacy','password':'wrong'},HTTP_X_CSRFTOKEN=self.token)
            self.assertNotEqual(response.status_code,429)
        self.assertEqual(self.client.post('/admin/login/',{'username':'nieistniejacy','password':'wrong'},HTTP_X_CSRFTOKEN=self.token).status_code,429)
        self.assertEqual(self.client.get('/api/bootstrap')['Cache-Control'],'no-store')

    def test_security_headers_on_app_and_media(self):
        from django.http import HttpResponse
        from .security import AppHeadersMiddleware
        middleware=AppHeadersMiddleware(lambda request:HttpResponse('<html></html>',content_type='text/html'))
        from django.test import RequestFactory
        factory=RequestFactory()
        page=middleware(factory.get('/'))
        self.assertIn("object-src 'none'",page['Content-Security-Policy'])
        media=middleware(factory.get('/media/a.jpg'))
        self.assertIn('sandbox',media['Content-Security-Policy'])

    def test_contact_limit_ignores_untrusted_forwarded_for(self):
        import os
        from unittest.mock import patch
        data={'reply':'autor@example.org','subject':'Pytanie','message':'Dzień dobry'}
        with patch.dict(os.environ,{'CONTACT_TO_EMAIL':'kontakt@example.org'}),patch('core.views.EmailMessage.send',return_value=1):
            for i in range(6):
                data['reply']=f'autor{i}@example.org'
                response=self.client.post('/api/contact',data=json.dumps(data),content_type='application/json',HTTP_X_CSRFTOKEN=self.token,HTTP_X_FORWARDED_FOR=f'10.0.0.{i}')
                if i<5:self.assertEqual(response.status_code,200,response.content)
                else:self.assertEqual(response.status_code,429)

    def test_registration_bounded_and_login_accepts_admin_username(self):
        for _ in range(30):
            self.assertEqual(self.post('/api/auth/register',{'email':'bad','name':'A','password':'bad'}).status_code,400)
        self.assertEqual(self.post('/api/auth/register',{'email':'good@example.org','name':'Nowy','password':'Bezpieczne-Haslo-123'}).status_code,429)
        admin=User.objects.create_superuser(username='Administrator',email='',password='super-bezpieczne-123')
        c=Client(enforce_csrf_checks=True);c.get('/api/bootstrap')
        self.assertEqual(self.post('/api/auth/login',{'email':admin.username,'password':'super-bezpieczne-123'},c).status_code,200)

    def test_bad_payload_and_feeds_are_bounded(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post('/api/events',data='x'*101_000,content_type='application/json',HTTP_X_CSRFTOKEN=self.token).status_code,400)
        self.assertEqual(self.post('/api/events',{'title':'Absurdalna data','description':'Opis','place':'Sala','startsAt':'9999-12-31T23:59:59Z'}).status_code,400)
        for i in range(105):Announcement.objects.create(creator=self.owner,body=f'Ogłoszenie {i}')
        response=self.client.get('/api/announcements')
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(response.json()),60)
        self.assertEqual(len(self.client.get('/api/announcements?offset=60').json()),45)
        self.assertEqual(self.client.get('/api/announcements?offset=10001').status_code,400)

    def test_event_feeds_are_paged_and_separated_by_date(self):
        from datetime import timedelta
        from django.utils import timezone
        tomorrow=timezone.now()+timedelta(days=2)
        Event.objects.bulk_create([Event(creator=self.owner,title=f'Spotkanie {i}',description='Opis',starts_at=tomorrow+timedelta(minutes=i),place='Sala') for i in range(62)])
        Event.objects.create(creator=self.owner,title='Dawne',description='Opis',starts_at=timezone.now()-timedelta(days=3),place='Sala')
        self.assertEqual(len(self.client.get('/api/events?scope=upcoming').json()),60)
        self.assertEqual(len(self.client.get('/api/events?scope=upcoming&offset=60').json()),2)
        past=self.client.get('/api/events?scope=past').json()
        self.assertEqual(len(past),1)
        self.assertTrue(past[0]['archived'])

    def test_archived_event_cannot_accept_new_signup_or_task(self):
        from datetime import timedelta
        from django.utils import timezone
        event=Event.objects.create(creator=self.owner,title='Wczoraj',description='Opis',starts_at=timezone.now()-timedelta(days=2),place='Sala')
        task=Task.objects.create(event=event,title='Pomoc')
        self.client.force_login(self.other)
        self.assertTrue(self.client.get(f'/api/events/{event.pk}').json()['archived'])
        self.assertEqual(self.post(f'/api/events/{event.pk}/signup',{'anonymous':False}).status_code,400)
        self.assertEqual(self.post(f'/api/tasks/{task.pk}/claim',{}).status_code,400)



class SongbookTests(TestCase):
    def test_songbook_preview_download_and_visibility(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        with TemporaryDirectory() as directory:
            pdf = Path(directory) / 'piesni.pdf'
            with patch('core.views.songbook_path', return_value=pdf):
                self.assertFalse(self.client.get('/api/bootstrap').json()['songbookAvailable'])
                self.assertEqual(self.client.get('/api/songbook').status_code, 404)
                document = b'%PDF-1.4\n%%EOF\n'
                pdf.write_bytes(document)
                self.assertTrue(self.client.get('/api/bootstrap').json()['songbookAvailable'])

                preview = self.client.get('/api/songbook')
                self.assertEqual(preview.status_code, 200)
                self.assertEqual(preview['Content-Type'], 'application/pdf')
                self.assertEqual(preview['X-Frame-Options'], 'SAMEORIGIN')
                self.assertEqual(preview['Content-Disposition'], 'inline; filename="piesni.pdf"')
                self.assertEqual(b''.join(preview.streaming_content), document)

                download = self.client.get('/api/songbook?download=1')
                self.assertEqual(download['Content-Disposition'], 'attachment; filename="piesni.pdf"')
                self.assertEqual(b''.join(download.streaming_content), document)
                self.assertEqual(self.client.head('/api/songbook').status_code, 200)

                NavigationTab.objects.filter(key='songs').update(visible=False)
                self.assertFalse(self.client.get('/api/bootstrap').json()['navigation']['songs'])
                self.assertEqual(self.client.get('/api/songbook').status_code, 404)
                self.assertEqual(self.client.get('/api/songbook?download=1').status_code, 404)



class LeaderTests(TestCase):
    def test_leader_edits_without_taking_ownership_and_assigns_to_active_account(self):
        from datetime import timedelta
        from django.contrib.auth.models import Group
        from django.utils import timezone
        from .models import Notice, TaskClaim

        author = User.objects.create_user(username='author')
        leader = User.objects.create_user(username='leader')
        member = User.objects.create_user(username='member', email='member@example.org')
        event = Event.objects.create(creator=author,title='Spotkanie',description='Opis',
                                     starts_at=timezone.now()+timedelta(days=2),place='Sala',
                                     anonymous_author=True)
        task = Task.objects.create(event=event,title='Pomoc')
        announcement = Announcement.objects.create(creator=author,body='Ogłoszenie',anonymous_author=True)
        event_url=f'/api/events/{event.id}'
        announcement_url=f'/api/announcements/{announcement.id}'
        assign_url=f'/api/tasks/{task.id}/assign'
        event_fields={'title':'Zmienione','description':'Opis','place':'Sala',
                      'startsAt':event.starts_at.isoformat(),'anonymousAuthor':False}
        inactive=User.objects.create_user(username='inactive',is_active=False)
        Profile.objects.create(user=member,display_name='Uczestnik testowy')
        assignment={'userId':member.id}

        self.client.force_login(member)
        self.assertEqual(self.client.get(assign_url).status_code,403)
        self.assertEqual(self.client.post(assign_url,assignment,content_type='application/json').status_code,403)
        self.assertEqual(self.client.patch(event_url,event_fields,content_type='application/json').status_code,403)
        self.assertFalse(self.client.get(event_url).json()['canEdit'])

        leader.groups.add(Group.objects.get(name='Lider'))
        self.client.force_login(leader)
        self.assertTrue(self.client.get('/api/bootstrap').json()['user']['leader'])
        event_result=self.client.patch(event_url,event_fields,content_type='application/json')
        self.assertEqual(event_result.status_code,200,event_result.content)
        self.assertTrue(event_result.json()['canEdit'])
        self.assertFalse(event_result.json()['mine'])
        self.assertTrue(event_result.json()['anonymousAuthor'])
        tasks=self.client.put(event_url+'/tasks',{'tasks':[{'id':task.id,'title':'Przygotuj salę'}]},content_type='application/json')
        self.assertEqual(tasks.status_code,200,tasks.content)
        edited=self.client.patch(announcement_url,{'body':'Nowa treść','anonymousAuthor':False},content_type='application/json')
        self.assertEqual(edited.status_code,200,edited.content)
        self.assertTrue(edited.json()['anonymousAuthor'])
        self.assertFalse(edited.json()['canDelete'])
        self.assertEqual(self.client.delete(event_url).status_code,403)
        self.assertEqual(self.client.delete(announcement_url).status_code,403)
        self.assertEqual(self.client.get('/api/admin/settings').status_code,403)

        candidates=self.client.get(assign_url).json()
        self.assertIn({'id':member.id,'name':'Uczestnik testowy'},candidates)
        self.assertTrue(all(set(candidate)=={'id','name'} for candidate in candidates))
        self.assertNotIn(inactive.id,[candidate['id'] for candidate in candidates])
        self.assertNotIn(leader.id,[candidate['id'] for candidate in candidates])
        self.assertEqual(self.client.post(assign_url,{'userId':inactive.id},content_type='application/json').status_code,404)
        for _ in range(2):
            assigned=self.client.post(assign_url,assignment,content_type='application/json')
            self.assertEqual(assigned.status_code,200,assigned.content)
        self.assertNotIn(member.id,[candidate['id'] for candidate in self.client.get(assign_url).json()])
        self.assertEqual(TaskClaim.objects.filter(task=task,user=member).count(),1)
        self.assertEqual(Notice.objects.filter(user=member,text='Przydzielono Ci zadanie: Przygotuj salę.').count(),1)
        Event.objects.filter(pk=event.id).update(starts_at=timezone.now()-timedelta(days=2))
        self.assertEqual(self.client.post(assign_url,assignment,content_type='application/json').status_code,400)
        leader.groups.clear()
        self.assertEqual(self.client.post(assign_url,assignment,content_type='application/json').status_code,403)



class ContactLinksTests(TestCase):
    def test_admin_manages_public_links_and_rejects_other_schemes(self):
        admin = User.objects.create_superuser(username='links-admin')
        member = User.objects.create_user(username='links-member')
        endpoint = '/api/admin/settings'
        self.client.force_login(admin)
        settings = self.client.get(endpoint).json()
        links = [
            {'label': ' Strona kościoła ', 'url': ' https://church.example.org '},
            {'label': 'Inna wspólnota', 'url': 'https://community.example.org'},
        ]
        settings['contact']['links'] = links
        self.assertEqual(self.client.patch(endpoint, settings, content_type='application/json').status_code, 200)
        expected = [{key: value.strip() for key, value in link.items()} for link in links]
        guest = Client()
        self.assertEqual(guest.get('/api/bootstrap').json()['contactDetails']['links'], expected)

        settings['contact']['links'] = [{'label': 'Niedozwolony adres', 'url': 'javascript:alert(1)'}]
        self.assertEqual(self.client.patch(endpoint, settings, content_type='application/json').status_code, 400)
        self.assertEqual(guest.get('/api/bootstrap').json()['contactDetails']['links'], expected)
        guest.force_login(member)
        self.assertEqual(guest.patch(endpoint, settings, content_type='application/json').status_code, 403)

        del settings['contact']['links']
        settings['navigation']['contact'] = False
        self.assertEqual(self.client.patch(endpoint, settings, content_type='application/json').status_code, 200)
        self.assertEqual(guest.get('/api/bootstrap').json()['contactDetails']['links'], [])
        self.assertEqual(self.client.get(endpoint).json()['contact']['links'], expected)
        settings['contact']['links'] = []
        self.assertEqual(self.client.patch(endpoint, settings, content_type='application/json').status_code, 200)
        self.assertEqual(self.client.get(endpoint).json()['contact']['links'], [])



class SongbookUploadTests(TestCase):
    def test_admin_replaces_songbook_and_other_users_cannot_upload(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile

        url = '/api/songbook'
        admin = User.objects.create_superuser(username='songbook-admin')
        member = User.objects.create_user(username='songbook-member')
        def file(data):
            return SimpleUploadedFile('book.pdf', data, content_type='application/pdf')
        first = b'%PDF-1.4\n% first\n%%EOF\n'
        second = b'%PDF-1.4\n% second\n%%EOF\n'
        guest = Client()
        self.assertEqual(guest.post(url, {'pdf': file(first)}).status_code, 401)
        self.client.force_login(member)
        self.assertEqual(self.client.post(url, {'pdf': file(first)}).status_code, 403)

        with TemporaryDirectory() as folder:
            fallback = Path(folder) / 'piesni.pdf'
            fallback.write_bytes(first)
            with patch('core.views.songbook_path', return_value=fallback):
                self.assertEqual(b''.join(guest.get(url).streaming_content), first)
                secured = Client(enforce_csrf_checks=True)
                secured.force_login(admin)
                secured.get('/api/bootstrap')
                csrf = secured.cookies['csrftoken'].value
                self.assertEqual(secured.post(url, {'pdf': file(second)}).status_code, 403)
                def upload(data):
                    return secured.post(url, {'pdf': file(data)}, HTTP_X_CSRFTOKEN=csrf)
                self.assertEqual(upload(second).status_code, 200)
                fallback.unlink()
                self.assertTrue(guest.get('/api/bootstrap').json()['songbookAvailable'])
                self.assertEqual(upload(b'not a PDF').status_code, 400)
                self.assertEqual(b''.join(guest.get(url).streaming_content), second)
                header, footer = b'%PDF-1.4\n', b'%%EOF'
                limit = 25_000_000
                at_limit = header + b'x' * (limit - len(header) - len(footer)) + footer
                above_limit = at_limit + b'\n'
                self.assertEqual(upload(at_limit).status_code, 200)
                self.assertEqual(upload(above_limit).status_code, 413)
                preview = guest.get(url)
                self.assertEqual(int(preview['Content-Length']), limit)
                preview.close()
                self.assertEqual(upload(first).status_code, 200)
                download = guest.get(url+'?download=1')
                self.assertIn('attachment', download['Content-Disposition'])
                self.assertEqual(b''.join(download.streaming_content), first)

                NavigationTab.objects.filter(key='songs').update(visible=False)
                self.assertEqual(guest.get(url).status_code, 404)
                self.assertEqual(upload(second).status_code, 200)
                self.assertEqual(guest.get(url+'?download=1').status_code, 404)



class AdminRoleTests(TestCase):
    def test_only_superuser_can_list_and_change_leader_role(self):
        from django.contrib.auth.models import Group

        url = '/api/admin/roles'
        admin = User.objects.create_superuser(username='role-admin')
        leader = User.objects.create_user(username='role-leader')
        group = Group.objects.get(name='Lider')
        leader.groups.add(group)
        match = User.objects.create_user(username='role-member', email='member@example.org')
        Profile.objects.create(user=match, display_name='Uczestnik Testowy')
        User.objects.create_user(username='role-inactive', email='member@example.org', is_active=False)
        other_group = Group.objects.create(name='Inna grupa')
        match.groups.add(other_group)

        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_login(leader)
        self.assertEqual(self.client.get(url).status_code, 403)
        data = {'userId': match.id, 'leader': True}
        self.assertEqual(self.client.patch(url, data, content_type='application/json').status_code, 403)

        client = Client(enforce_csrf_checks=True)
        client.force_login(admin)
        listed = client.get(url, {'q': 'UCZESTNIK'}).json()
        self.assertEqual([(item['id'], item['leader']) for item in listed['users']], [(match.id, False)])
        self.assertEqual([item['id'] for item in client.get(url, {'q': match.email}).json()['users']], [match.id])
        self.assertEqual(client.patch(url, data, content_type='application/json').status_code, 403)
        client.get('/api/bootstrap')
        csrf = client.cookies['csrftoken'].value
        def update(payload):
            return client.patch(url, payload, content_type='application/json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(update({**data, 'leader': 'true'}).status_code, 400)
        self.assertEqual(update(data).status_code, 200)
        self.assertTrue(match.groups.filter(pk=group.pk).exists())
        self.client.force_login(match)
        self.assertTrue(self.client.get('/api/bootstrap').json()['user']['leader'])
        self.assertEqual(update({**data, 'leader': False}).status_code, 200)
        self.assertFalse(self.client.get('/api/bootstrap').json()['user']['leader'])
        self.assertTrue(match.groups.filter(pk=other_group.pk).exists())
        match.refresh_from_db()
        self.assertFalse(match.is_staff)
        self.assertFalse(match.is_superuser)



class EventImageRemovalTests(TestCase):
    def test_only_event_editor_can_remove_photo_and_storage_is_cleaned(self):
        from tempfile import TemporaryDirectory
        from django.contrib.auth.models import Group
        from django.core.files.base import ContentFile
        from django.test import override_settings
        from django.utils import timezone

        owner = User.objects.create_user(username='photo-owner')
        visitor = User.objects.create_user(username='photo-visitor')
        leader = User.objects.create_user(username='photo-leader')
        leader.groups.add(Group.objects.get(name='Lider'))
        event = Event.objects.create(creator=owner, title='Spotkanie', description='Opis',
                                     starts_at=timezone.now(), place='Sala')
        url = f'/api/events/{event.pk}/image'
        with TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            event.image.save('test.jpg', ContentFile(b'test'))
            name = event.image.name
            storage = event.image.storage
            self.assertEqual(self.client.delete(url).status_code, 401)
            self.client.force_login(visitor)
            self.assertEqual(self.client.delete(url).status_code, 403)
            self.assertTrue(storage.exists(name))

            secured = Client(enforce_csrf_checks=True)
            secured.force_login(leader)
            self.assertEqual(secured.delete(url).status_code, 403)
            secured.get('/api/bootstrap')
            csrf = secured.cookies['csrftoken'].value
            with self.captureOnCommitCallbacks(execute=True):
                result = secured.delete(url, HTTP_X_CSRFTOKEN=csrf)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()['image'], '')
            self.assertFalse(storage.exists(name))
            event.refresh_from_db()
            self.assertFalse(event.image)

            self.client.force_login(owner)
            self.assertEqual(self.client.delete(url).status_code, 200)

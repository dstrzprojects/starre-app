import { ChangeDetectorRef, Component, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Api, AdminSettings, Announcement, Bootstrap, CalendarEvent, ContactDetails, EventCounts, EventItem, Goal, Notice, Payment, Person, RoleUser, Task, TaskAssignee } from './api';

type Page='home'|'announcements'|'events'|'finance'|'tasks'|'account'|'contact'|'support'|'detail'|'eventForm'|'announcementForm'|'archive'|'transfer'|'notices'|'adminSettings'|'songs';
type PageHistoryState={starrePage?:Page;eventId?:number};
@Component({selector:'app-root',standalone:true,imports:[CommonModule,FormsModule],templateUrl:'./app.html',styleUrl:'./app.css'})
export class App {
  private api=inject(Api);private cd=inject(ChangeDetectorRef);
  page:Page='home';previous:Page='home';loading=true;busy=false;error='';success='';navigationReady=false;
  user:Person|null=null;events:EventItem[]=[];announcements:Announcement[]=[];goals:Goal[]=[];payment:Payment={name:'',address:'',phone:'',account:''};support={name:'',address:'',phone:'',account:''};contactDetails:ContactDetails={name:'',email:'',phone:'',address:'',links:[]};adminSettings:AdminSettings={contact:{visible:true,name:'',email:'',phone:'',address:'',links:[]},payment:{name:'',address:'',phone:'',account:''},support:{visible:true,name:'',address:'',phone:'',account:''},navigation:{home:true,announcements:true,events:true,finance:true,tasks:true,songs:true,contact:true,support:true}};navigation:Bootstrap['navigation']={home:false,announcements:false,events:false,finance:false,tasks:false,songs:false,contact:false,support:false};contactAvailable=false;songbookAvailable=false;
  moreUpcoming=false;morePast=false;moreAnnouncements=false;upcomingEventCount=0;pastEventCount=0;eventSubmitAttempted=false;
  private lastCalendarTap:{date:string;time:number}|null=null;
  private calendarRequestId=0;
  calendarMode=true;calendarMonth=this.monthKey(new Date());calendarEvents:CalendarEvent[]=[];selectedCalendarDate='';calendarLoading=false;
  readonly calendarWeekdays=['Pon','Wt','Śr','Czw','Pt','Sob','Niedz'];
  selected:EventItem|null=null;selectedGoal:Goal|null=null;method:'blik'|'bank'='blik';notices:Notice[]=[];
  installPrompt:any=null;installCtaHidden=false;showInstallHelp=false;
  loginMode:'login'|'register'='login';credentials={name:'',email:'',password:''};
  profile={name:'',phone:'',showName:true};
  assignmentTask:Task|null=null;
  taskAssignees:TaskAssignee[]=[];
  assignmentLoading=false;
  assignmentSaving=false;
  assignmentError='';
  roleQuery='';
  roleUsers:RoleUser[]|null=null;
  moreRoleUsers=false;
  editingOthersContent=false;
  eventDraft={id:0,title:'',description:'',topicSummary:'',startsAt:'',place:'',anonymousAuthor:false,tasks:[] as {id?:number,title:string}[]};
  image:File|null=null;
  currentEventImage='';
  removeEventImage=false;
  announcementDraft={id:0,body:'',anonymousAuthor:false};
  contact={reply:'',subject:'Uwagi do aplikacji',message:''};
  readonly verse='Jak bowiem w jednym ciele mamy wiele członków, a nie wszystkie członki spełniają tę samą czynność – podobnie wszyscy razem tworzymy jedno ciało w Chrystusie, a każdy z osobna jesteśmy nawzajem dla siebie członkami.';
  constructor(){this.installCtaHidden=this.isStandalone()||this.wasInstallCtaHidden();window.addEventListener('beforeinstallprompt',(e:Event)=>{e.preventDefault();this.installPrompt=e;this.changed()});window.addEventListener('appinstalled',()=>{this.hideInstallCta();this.installPrompt=null;this.changed()});window.addEventListener('popstate',()=>void this.restoreHistoryPage());void this.initialize()}
  private changed(){this.cd.markForCheck()}
  async initialize(){try{const data=await this.api.call<Bootstrap>('bootstrap');this.user=data.user;this.goals=data.goals;this.payment=data.payment;this.support=data.support;this.contactDetails=data.contactDetails;this.navigation=data.navigation;this.navigationReady=true;const target=this.historyTarget();this.page=target?this.pageAfterReload(target.starrePage||'home'):this.navigation.home?'home':this.firstVisiblePage();this.page=this.visibleOrFallback(this.page);this.contactAvailable=data.contactAvailable;this.songbookAvailable=data.songbookAvailable;await Promise.all([this.refreshEvents(),this.refreshAnnouncements()]);if(this.page==='detail'&&target?.eventId)this.selected=await this.api.call<EventItem>('events/'+target.eventId);this.contact.reply=this.user?.email||'';if(this.user)this.profile={name:this.user.name,phone:this.user.phone,showName:this.user.showName};this.writeHistory(this.page,true);if(this.page==='events'&&this.calendarMode)await this.loadCalendarMonth()}catch(e){this.fail(e)}finally{this.loading=false;this.changed()}}
  async refreshEvents(){const [upcoming,past,counts]=await Promise.all([this.api.call<EventItem[]>('events?scope=upcoming'),this.api.call<EventItem[]>('events?scope=past'),this.api.call<EventCounts>('events/counts')]);this.events=[...upcoming,...past];this.upcomingEventCount=counts.upcoming;this.pastEventCount=counts.past;this.moreUpcoming=this.upcoming.length<this.upcomingEventCount;this.morePast=this.past.length<this.pastEventCount;this.changed()}
  async refreshAnnouncements(){this.announcements=await this.api.call<Announcement[]>('announcements');this.moreAnnouncements=this.announcements.length===60;this.changed()}
  async refreshViewerData(){await Promise.all([this.refreshEvents(),this.refreshAnnouncements()]);if(this.selected)this.selected=await this.api.call<EventItem>('events/'+this.selected.id);this.changed()}
  async loadMoreEvents(scope:'upcoming'|'past'){await this.action(async()=>{const offset=this.events.filter(e=>e.archived===(scope==='past')).length;const more=await this.api.call<EventItem[]>(`events?scope=${scope}&offset=${offset}`);const ids=new Set(this.events.map(e=>e.id));this.events.push(...more.filter(e=>!ids.has(e.id)));if(scope==='past')this.morePast=this.past.length<this.pastEventCount;else this.moreUpcoming=this.upcoming.length<this.upcomingEventCount})}
  async loadMoreAnnouncements(){await this.action(async()=>{const more=await this.api.call<Announcement[]>(`announcements?offset=${this.announcements.length}`);const ids=new Set(this.announcements.map(a=>a.id));this.announcements.push(...more.filter(a=>!ids.has(a.id)));this.moreAnnouncements=more.length===60})}
  private sectionFor(page:Page):keyof Bootstrap['navigation']|null{switch(page){case'home':return'home';case'announcements':case'announcementForm':return'announcements';case'events':case'archive':case'detail':case'eventForm':return'events';case'finance':case'transfer':return'finance';case'tasks':return'tasks';case'songs':return'songs';case'contact':return'contact';case'support':return'support';default:return null}}
  private firstVisiblePage():Page{const first=(['home','announcements','events','finance','tasks','songs','contact','support'] as const).find(key=>this.navigation[key]);return first||'account'}
  private isPage(value:unknown):value is Page{return typeof value==='string'&&['home','announcements','events','finance','tasks','account','contact','support','detail','eventForm','announcementForm','archive','transfer','notices','adminSettings','songs'].includes(value)}
  private historyTarget():PageHistoryState|null{const state=window.history.state as PageHistoryState|null;const hash=window.location.hash.slice(1).split('/');const page=this.isPage(state?.starrePage)?state!.starrePage:this.isPage(hash[0])?hash[0]:undefined;const eventId=Number(state?.eventId||hash[1])||undefined;return page?{starrePage:page,eventId}:null}
  private pageAfterReload(page:Page):Page{switch(page){case'eventForm':return'events';case'announcementForm':return'announcements';case'adminSettings':case'notices':return'account';case'transfer':return'finance';default:return page}}
  private visibleOrFallback(page:Page):Page{const section=this.sectionFor(page);return section&&!this.navigation[section]?this.firstVisiblePage():page}
  private writeHistory(page:Page,replace=false){const eventId=page==='detail'?this.selected?.id:undefined;const state:PageHistoryState={starrePage:page,eventId};const url=page==='detail'&&eventId?`#${page}/${eventId}`:`#${page}`;if(replace)window.history.replaceState(state,'',url);else window.history.pushState(state,'',url)}
  private async restoreHistoryPage(){const target=this.historyTarget();let page=target?.starrePage||'home';page=this.visibleOrFallback(page);this.page=page;this.error='';this.success='';if(page==='detail'&&target?.eventId){try{this.selected=await this.api.call<EventItem>('events/'+target.eventId)}catch(e){this.fail(e)}}this.changed();window.scrollTo(0,0);if(page==='events'&&this.calendarMode)await this.loadCalendarMonth()}
  navigate(page:Page){page=this.visibleOrFallback(page);const current=this.historyTarget();if(page!==this.page||(page==='detail'&&current?.eventId!==this.selected?.id))this.writeHistory(page);this.page=page;this.error='';this.success='';this.changed();window.scrollTo(0,0);if(page==='events'&&this.calendarMode)void this.loadCalendarMonth()}
  back(){this.navigate(this.previous||'events')}
  async action(fn:()=>Promise<void>){this.busy=true;this.error='';this.success='';this.changed();try{await fn()}catch(e){this.fail(e)}finally{this.busy=false;this.changed()}}
  fail(e:unknown){this.error=e instanceof Error?e.message:'Wystąpił błąd.';this.changed()}
  toast(s:string){this.success=s;this.changed()}
  now(){return new Date()}
  date(v:string){return new Intl.DateTimeFormat('pl-PL',{day:'numeric',month:'long',timeZone:'Europe/Warsaw'}).format(new Date(v))}
  day(v:string){return new Intl.DateTimeFormat('pl-PL',{weekday:'long',hour:'2-digit',minute:'2-digit',timeZone:'Europe/Warsaw'}).format(new Date(v))}
  time(v:string){return new Intl.DateTimeFormat('pl-PL',{hour:'2-digit',minute:'2-digit',timeZone:'Europe/Warsaw'}).format(new Date(v))}
  private monthKey(value:Date){return new Intl.DateTimeFormat('sv-SE',{year:'numeric',month:'2-digit',timeZone:'Europe/Warsaw'}).format(value)}
  private dayKey(value:string){return new Intl.DateTimeFormat('sv-SE',{year:'numeric',month:'2-digit',day:'2-digit',timeZone:'Europe/Warsaw'}).format(new Date(value))}
  get calendarTitle(){const [year,month]=this.calendarMonth.split('-').map(Number);return new Intl.DateTimeFormat('pl-PL',{month:'long',year:'numeric',timeZone:'Europe/Warsaw'}).format(new Date(Date.UTC(year,month-1,15,12)))}
  get calendarDays(){const [year,month]=this.calendarMonth.split('-').map(Number);const first=new Date(Date.UTC(year,month-1,1));const offset=(first.getUTCDay()+6)%7;const count=new Date(Date.UTC(year,month,0)).getUTCDate();const cells=Math.ceil((offset+count)/7)*7;const today=this.dayKey(new Date().toISOString());return Array.from({length:cells},(_,index)=>{const date=new Date(Date.UTC(year,month-1,1-offset+index));const key=date.toISOString().slice(0,10);return{key,number:date.getUTCDate(),current:date.getUTCFullYear()===year&&date.getUTCMonth()+1===month,today:key===today,events:this.calendarEvents.filter(event=>this.dayKey(event.startsAt)===key)}})}
  get previousCalendarDisabled(){return this.calendarMonth<='2000-01'}
  get nextCalendarDisabled(){return this.calendarMonth>='2100-12'}
  get calendarDayTitle(){if(!this.selectedCalendarDate)return '';const [year,month,day]=this.selectedCalendarDate.split('-').map(Number);return new Intl.DateTimeFormat('pl-PL',{weekday:'long',day:'numeric',month:'long',timeZone:'Europe/Warsaw'}).format(new Date(Date.UTC(year,month-1,day,12)))}
  get selectedCalendarEvents(){return this.calendarEvents.filter(event=>this.dayKey(event.startsAt)===this.selectedCalendarDate).sort((a,b)=>a.startsAt.localeCompare(b.startsAt))}
  async setCalendarMode(enabled:boolean){this.calendarMode=enabled;if(enabled)await this.loadCalendarMonth();this.changed()}
  async changeCalendarMonth(amount:number){const [year,month]=this.calendarMonth.split('-').map(Number);const next=new Date(Date.UTC(year,month-1+amount,1));this.calendarMonth=`${next.getUTCFullYear()}-${String(next.getUTCMonth()+1).padStart(2,'0')}`;this.selectedCalendarDate='';await this.loadCalendarMonth()}
  onCalendarDayClick(date:string,event:MouseEvent){
    const previous=this.lastCalendarTap;
    const time=event.timeStamp;
    const isPointerClick=event.detail>0;
    if(this.user&&isPointerClick&&previous?.date===date&&time>=previous.time&&time-previous.time<=400){
      this.lastCalendarTap=null;
      this.newEvent(date);
      return;
    }
    this.lastCalendarTap=isPointerClick?{date,time}:null;
    void this.selectCalendarDate(date);
  }
  async selectCalendarDate(date:string){
    this.selectedCalendarDate=date;
    if(date.slice(0,7)!==this.calendarMonth){
      this.calendarMonth=date.slice(0,7);
      await this.loadCalendarMonth();
      return;
    }
    this.changed();
  }
  async loadCalendarMonth(){
    const month=this.calendarMonth;
    const requestId=++this.calendarRequestId;
    this.calendarEvents=[];
    this.calendarLoading=true;
    this.changed();
    try{
      const events=await this.api.call<CalendarEvent[]>(`events/calendar?month=${month}`);
      if(requestId!==this.calendarRequestId)return;
      this.calendarEvents=events;
      if(this.selectedCalendarDate.slice(0,7)!==month){
        const today=this.dayKey(new Date().toISOString());
        this.selectedCalendarDate=today.slice(0,7)===month?today:events[0]?this.dayKey(events[0].startsAt):`${month}-01`;
      }
    }catch(e){if(requestId===this.calendarRequestId)this.fail(e)}
    finally{if(requestId===this.calendarRequestId){this.calendarLoading=false;this.changed()}}
  }
  localInput(v:string){return new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Warsaw',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(v)).replace(' ','T')}
  hasPassed(e:EventItem){const eventDay=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Warsaw',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(e.startsAt));const today=new Intl.DateTimeFormat('sv-SE',{timeZone:'Europe/Warsaw',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());return eventDay<today}
  get upcoming(){return this.events.filter(e=>!this.hasPassed(e)).sort((a,b)=>a.startsAt.localeCompare(b.startsAt))}
  get past(){return this.events.filter(e=>this.hasPassed(e)).sort((a,b)=>b.startsAt.localeCompare(a.startsAt))}
  get next(){return this.upcoming[0]||null}
  get archivedTaskEvents(){return this.past.filter(e=>(e.tasks?.length??0)>0)}
  get myTasks(){return this.upcoming.flatMap(e=>(e.tasks||[]).filter(t=>t.mine).map(t=>({e,t})))}
  async openEvent(id:number){await this.action(async()=>{this.previous=this.page;this.selected=await this.api.call<EventItem>('events/'+id);this.navigate('detail')})}
  async auth(){await this.action(async()=>{const path=this.loginMode==='register'?'auth/register':'auth/login';const data=await this.api.call<{user:Person}>(path,'POST',this.credentials);this.user=data.user;this.profile={name:data.user.name,phone:data.user.phone,showName:data.user.showName};this.contact.reply=data.user.email;this.credentials.password='';await this.refreshViewerData();this.navigate('home');this.toast('Zalogowano.')})}
  async logout(){await this.action(async()=>{await this.api.call('auth/logout','POST',{});this.user=null;this.roleQuery='';this.roleUsers=null;this.moreRoleUsers=false;await this.refreshViewerData();this.navigate('home');this.toast('Wylogowano.')})}
  async saveProfile(){await this.action(async()=>{const data=await this.api.call<{user:Person}>('profile','PATCH',this.profile);this.user=data.user;this.toast('Zapisano profil.')})}
  async signup(anonymous=false){if(!this.selected)return;await this.action(async()=>{this.selected=await this.api.call<EventItem>(`events/${this.selected!.id}/signup`,'POST',{anonymous});await this.refreshEvents();this.toast('Zapisano na spotkanie.')})}
  async togglePresence(){if(!this.selected)return;await this.action(async()=>{const was=this.selected!.presenceConfirmed;if(was&&!confirm('Czy na pewno chcesz zrezygnować z potwierdzenia przybycia?'))return;this.selected=await this.api.call<EventItem>(`events/${this.selected!.id}/presence`,was?'DELETE':'POST');this.toast(was?'Cofnięto potwierdzenie.':'Obecność potwierdzona.')})}
  async cancelSignup(){if(!this.selected)return;await this.action(async()=>{this.selected=await this.api.call<EventItem>(`events/${this.selected!.id}/signup`,'DELETE');await this.refreshEvents();this.toast('Anulowano zapis.')})}
  async openAssignment(task:Task,dialog:HTMLDialogElement){
    if(!this.user?.leader||dialog.open||this.assignmentSaving)return;
    this.assignmentTask=task;
    dialog.showModal();
    await this.loadTaskAssignees(task,dialog);
  }
  async loadTaskAssignees(task:Task,dialog:HTMLDialogElement){
    const viewer=this.user;
    this.taskAssignees=[];
    this.assignmentError='';
    this.assignmentLoading=true;
    this.changed();
    try{
      const candidates=await this.api.call<TaskAssignee[]>(`tasks/${task.id}/assign`);
      if(dialog.open&&this.user===viewer&&this.assignmentTask===task)this.taskAssignees=candidates;
    }catch(e){
      if(dialog.open&&this.user===viewer&&this.assignmentTask===task)this.assignmentError=e instanceof Error?e.message:'Nie udało się wczytać użytkowników.';
    }finally{
      if(this.assignmentTask===task){this.assignmentLoading=false;this.changed()}
    }
  }
  resetAssignment(dialog:HTMLDialogElement){
    if(dialog.open)return;
    this.assignmentTask=null;
    this.taskAssignees=[];
    this.assignmentLoading=false;
    this.assignmentError='';
    this.changed();
  }
  async assignTask(task:Task,select:HTMLSelectElement,dialog:HTMLDialogElement){
    if(!this.user?.leader||this.assignmentSaving)return;
    const userId=Number(select.value);
    if(!this.taskAssignees.some(user=>user.id===userId)){select.reportValidity();return}
    this.assignmentError='';
    this.assignmentSaving=true;
    this.changed();
    try{
      const event=await this.api.call<EventItem>(`tasks/${task.id}/assign`,'POST',{userId});
      if(this.selected?.id===event.id)this.selected=event;
      this.events=this.events.map(item=>item.id===event.id?event:item);
      dialog.close();
      this.toast('Zadanie przydzielone.');
    }catch(e){this.assignmentError=e instanceof Error?e.message:'Nie udało się przydzielić zadania.'}
    finally{this.assignmentSaving=false;this.changed()}
  }
  async claim(task:Task){if(!this.user){this.navigate('account');return}await this.action(async()=>{const e=await this.api.call<EventItem>(`tasks/${task.id}/claim`,task.mine?'DELETE':'POST');this.selected=e;this.events=this.events.map(x=>x.id===e.id?e:x);this.toast(task.mine?'Zrezygnowano z zadania.':'Wybrano zadanie.')})}
  newEvent(date?:string){if(!this.user){this.navigate('account');return}this.editingOthersContent=false;this.previous=this.page;this.eventSubmitAttempted=false;this.eventDraft={id:0,title:'',description:'',topicSummary:'',startsAt:date?`${date}T18:00`:'',place:'',anonymousAuthor:false,tasks:[{title:''}]};this.image=null;this.currentEventImage='';this.removeEventImage=false;this.navigate('eventForm')}
  editEvent(e:EventItem){this.editingOthersContent=!e.mine;this.previous=this.page;this.eventSubmitAttempted=false;this.eventDraft={id:e.id,title:e.title,description:e.description,topicSummary:e.topicSummary||'',startsAt:this.localInput(e.startsAt),place:e.place,anonymousAuthor:e.anonymousAuthor,tasks:(e.tasks||[]).map(t=>({id:t.id,title:t.title}))};this.image=null;this.currentEventImage=e.image;this.removeEventImage=false;this.navigate('eventForm')}
  addTask(){this.eventDraft.tasks.push({title:''})}
  removeTask(i:number){this.eventDraft.tasks.splice(i,1)}
  async saveEvent(){this.eventSubmitAttempted=true;const d=this.eventDraft;if(!d.title.trim()||!d.startsAt||Number.isNaN(Date.parse(d.startsAt))||!d.place.trim()||!d.description.trim()){this.error='Uzupełnij wymagane pola oznaczone gwiazdką.';this.changed();return}await this.action(async()=>{const event=await this.api.call<EventItem>(d.id?'events/'+d.id:'events',d.id?'PATCH':'POST',{title:d.title,description:d.description,topicSummary:d.topicSummary,place:d.place,startsAt:new Date(d.startsAt).toISOString(),anonymousAuthor:d.anonymousAuthor});let current=event;if(this.image){const form=new FormData();form.append('image',this.image);current=await this.api.call<EventItem>(`events/${event.id}/image`,'POST',form)}current=await this.api.call<EventItem>(`events/${event.id}/tasks`,'PUT',{tasks:d.tasks.filter(t=>t.title.trim())});if(this.removeEventImage&&!this.image){current=await this.api.call<EventItem>(`events/${event.id}/image`,'DELETE');this.currentEventImage='';this.removeEventImage=false}this.selected=current;await this.refreshEvents();this.navigate('detail');this.toast('Zapisano wydarzenie.')})}
  async deleteEvent(e:EventItem){if(!confirm('Usunąć wydarzenie?'))return;await this.action(async()=>{await this.api.call(`events/${e.id}`,'DELETE');this.selected=null;await this.refreshEvents();this.navigate('events')})}
  onImage(event:Event){
    this.image=(event.target as HTMLInputElement).files?.[0]||null;
    if(this.image)this.removeEventImage=false;
  }
  markEventImageForRemoval(input:HTMLInputElement){
    input.value='';
    this.image=null;
    this.removeEventImage=true;
  }
  newAnnouncement(){if(!this.user){this.navigate('account');return}this.editingOthersContent=false;this.previous='announcements';this.announcementDraft={id:0,body:'',anonymousAuthor:false};this.navigate('announcementForm')}
  editAnnouncement(a:Announcement){this.editingOthersContent=!a.mine;this.previous='announcements';this.announcementDraft={id:a.id,body:a.body,anonymousAuthor:a.anonymousAuthor};this.navigate('announcementForm')}
  async saveAnnouncement(){await this.action(async()=>{const d=this.announcementDraft;await this.api.call(d.id?'announcements/'+d.id:'announcements',d.id?'PATCH':'POST',d);await this.refreshAnnouncements();this.navigate('announcements');this.toast('Zapisano ogłoszenie.')})}
  async deleteAnnouncement(a:Announcement){if(!confirm('Usunąć ogłoszenie?'))return;await this.action(async()=>{await this.api.call('announcements/'+a.id,'DELETE');await this.refreshAnnouncements();this.toast('Usunięto ogłoszenie.')})}
  openTransfer(g:Goal,method:'blik'|'bank'){this.selectedGoal=g;this.method=method;this.previous='finance';this.navigate('transfer')}
  async copy(value:string){try{await navigator.clipboard.writeText(value);this.toast('Skopiowano.')}catch{this.fail(new Error('Nie udało się skopiować.'))}}
  async loadNotices(){if(!this.user){this.navigate('account');return}await this.action(async()=>{this.notices=await this.api.call<Notice[]>('notices');this.previous='account';this.navigate('notices')})}
  async readNotices(){await this.action(async()=>{await this.api.call('notices','POST',{});this.notices=this.notices.map(n=>({...n,read:true}))})}
  addContactLink(){
    if(this.adminSettings.contact.links.length<30)this.adminSettings.contact.links.push({label:'',url:''});
  }
  removeContactLink(index:number){this.adminSettings.contact.links.splice(index,1)}
  readonly songbookMaxMb=25;
  async uploadSongbook(input:HTMLInputElement){
    if(!this.user?.admin||this.busy)return;
    const file=input.files?.[0];
    if(!file){this.fail(new Error('Wybierz plik PDF.'));return}
    if(file.size>this.songbookMaxMb*1_000_000){this.fail(new Error(`Plik może mieć maksymalnie ${this.songbookMaxMb} MB.`));return}
    const data=new FormData();
    data.append('pdf',file);
    await this.action(async()=>{
      const result=await this.api.call<{songbookAvailable:boolean}>('songbook','POST',data);
      this.songbookAvailable=result.songbookAvailable;
      input.value='';
      this.toast('Śpiewnik został zapisany.');
    });
  }
  async openAdminSettings(){if(!this.user?.admin)return;await this.action(async()=>{this.adminSettings=await this.api.call<AdminSettings>('admin/settings');this.roleQuery='';this.roleUsers=null;this.moreRoleUsers=false;this.previous='account';this.navigate('adminSettings')})}
  hideRoleUsers(){
    this.roleUsers=null;
    this.moreRoleUsers=false;
  }
  async findRoleUsers(){
    if(!this.user?.admin||this.busy)return;
    await this.action(async()=>{
      const result=await this.api.call<{users:RoleUser[];more:boolean}>('admin/roles?q='+encodeURIComponent(this.roleQuery.trim()));
      this.roleUsers=result.users;
      this.moreRoleUsers=result.more;
    });
  }
  async setLeader(person:RoleUser){
    if(!this.user?.admin||this.busy)return;
    await this.action(async()=>{
      const result=await this.api.call<{id:number;leader:boolean}>('admin/roles','PATCH',{userId:person.id,leader:!person.leader});
      if(this.roleUsers)this.roleUsers=this.roleUsers.map(user=>user.id===result.id?{...user,leader:result.leader}:user);
      if(this.user?.id===result.id){
        this.user={...this.user,leader:result.leader};
        await this.refreshViewerData();
      }
      this.toast(result.leader?'Nadano rolę Lider.':'Odebrano rolę Lider.');
    });
  }
  async saveAdminSettings(){if(!this.user?.admin)return;await this.action(async()=>{await this.api.call('admin/settings','PATCH',this.adminSettings);this.navigation={...this.adminSettings.navigation};this.payment={...this.adminSettings.payment};this.support={name:this.adminSettings.support.name,address:this.adminSettings.support.address,phone:this.adminSettings.support.phone,account:this.adminSettings.support.account};const bootstrap=await this.api.call<Bootstrap>('bootstrap');this.contactDetails=bootstrap.contactDetails;this.navigation=bootstrap.navigation;this.navigationReady=true;this.contactAvailable=bootstrap.contactAvailable;this.songbookAvailable=bootstrap.songbookAvailable;this.toast('Zapisano ustawienia aplikacji.')})}
  private isStandalone(){return window.matchMedia('(display-mode: standalone)').matches||(navigator as Navigator&{standalone?:boolean}).standalone===true}
  private wasInstallCtaHidden(){try{return window.localStorage.getItem('starre-install-cta-hidden')==='1'}catch{return false}}
  private hideInstallCta(){this.installCtaHidden=true;try{window.localStorage.setItem('starre-install-cta-hidden','1')}catch{}}
  async install(){if(this.installPrompt){const prompt=this.installPrompt;await prompt.prompt();const choice=await prompt.userChoice;this.installPrompt=null;if(choice?.outcome==='accepted')this.hideInstallCta();this.changed()}else{this.showInstallHelp=true;this.hideInstallCta();this.changed()}}
  async sendContact(){await this.action(async()=>{await this.api.call('contact','POST',this.contact);this.contact.message='';this.toast('Wysłano wiadomość.')})}
}

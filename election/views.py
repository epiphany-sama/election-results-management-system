from django.shortcuts import render
from django.shortcuts import render
from .models import PollingUnit, Lga, AnnouncedPuResults, Ward
from django.db.models import Sum
from django.http import JsonResponse
from django.db import transaction
from django.db.models import Max
from django.shortcuts import render, redirect
from .models import States, Party
from django.utils import timezone
from django.contrib import messages


def polling_unit_results(request):
    delta_lgas = Lga.objects.filter(state_id=25).values_list('lga_id', flat=True)

    polling_units = PollingUnit.objects.filter(
        lga_id__in=delta_lgas
    ).order_by('polling_unit_name')
    
    selected_unit = None
    selected_ward = None
    selected_lga = None
    results = []

    unit_id = request.GET.get('unit')

    if unit_id:
        selected_unit = polling_units.filter(uniqueid=unit_id).first()

        if selected_unit:
            selected_ward = Ward.objects.filter(
                ward_id=selected_unit.ward_id,
                lga_id=selected_unit.lga_id
            ).first()

            selected_lga = Lga.objects.filter(
                lga_id=selected_unit.lga_id,
                state_id=25
            ).first()
            results = AnnouncedPuResults.objects.filter(
                polling_unit_uniqueid=str(selected_unit.uniqueid)
            )

    return render(request, 'election/results.html', {
        'polling_units': polling_units,
        'selected_unit': selected_unit,
        'selected_ward': selected_ward,
        'selected_lga': selected_lga,
        'results': results,
    })


def total_lga_results(request):
    lgas = Lga.objects.all()
    selected_lga = None
    results = []

    lga_id = request.GET.get('lga')

    if lga_id:
        selected_lga = Lga.objects.filter(uniqueid=lga_id).first()

        if selected_lga:
            polling_unit_ids = PollingUnit.objects.filter(lga_id=selected_lga.lga_id).values_list('uniqueid', flat=True)
    
            results = AnnouncedPuResults.objects.filter(
                    polling_unit_uniqueid__in=map(str, polling_unit_ids)
                ).values('party_abbreviation').annotate(
                    total_votes=Sum('party_score')
                )

    return render(request, 'election/total_results.html', {
    'lgas': lgas,
    'selected_lga': selected_lga,
    'results': results,
})

   
def get_lgas(request):
    state_id = request.GET.get('state_id')

    lgas = Lga.objects.filter(
        state_id=state_id
    ).order_by('lga_name')

    data = [
        {'id': lga.lga_id, 'name': lga.lga_name}
        for lga in lgas
    ]

    return JsonResponse(data, safe=False)


def get_wards(request):
    lga_id = request.GET.get('lga_id')

    wards = Ward.objects.filter(
        lga_id=lga_id
    ).order_by('ward_name')

    data = [
        {'id': ward.uniqueid, 'name': ward.ward_name}
        for ward in wards
    ]

    return JsonResponse(data, safe=False)


def add_polling_unit(request):
    states = States.objects.all().order_by('state_name')
    parties = Party.objects.all().order_by('partyid')

    if request.method == 'POST':
        state_id = request.POST.get('state')
        lga_id = request.POST.get('lga')
        ward_id = request.POST.get('ward')
        name = request.POST.get('polling_unit_name')
        number = request.POST.get('polling_unit_number')
        description = request.POST.get('description')

        lga = Lga.objects.filter(
            lga_id=lga_id,
            state_id=state_id
        ).first()

        selected_ward = Ward.objects.filter(
            uniqueid=ward_id,
            lga_id=lga_id
        ).first()

        if not lga or not selected_ward or not name:
            return render(request, 'election/add_polling_unit.html', {
                'states': states,
                'parties': parties,
                'error': 'Please provide valid polling unit details.',
            })

        scores = {}

        for party in parties:
            score = request.POST.get(f'score_{party.partyid}')

            try:
                score = int(score)
                if score < 0:
                    raise ValueError
                scores[party.partyid] = score
            except (ValueError, TypeError):
                return render(request, 'election/add_polling_unit.html', {
                    'states': states,
                    'parties': parties,
                    'error': f'Enter a valid non-negative score for {party.partyid}.',
                })

        with transaction.atomic():
            last_id = PollingUnit.objects.filter(
                lga_id=lga_id,
                ward_id=selected_ward.ward_id
            ).aggregate(Max('polling_unit_id'))['polling_unit_id__max'] or 0

            new_unit = PollingUnit.objects.create(
                polling_unit_id=last_id + 1,
                ward_id=selected_ward.ward_id,
                lga_id=lga_id,
                uniquewardid=selected_ward.uniqueid,
                polling_unit_number=number or None,
                polling_unit_name=name,
                polling_unit_description=description,
                entered_by_user='assessment',
                date_entered=timezone.now(),
                user_ip_address=request.META.get('REMOTE_ADDR', '')
            )

            for party in parties:
                AnnouncedPuResults.objects.create(
                    polling_unit_uniqueid=str(new_unit.uniqueid),
                    party_abbreviation=party.partyid,
                    party_score=scores[party.partyid],
                    entered_by_user='assessment',
                    date_entered=timezone.now(),
                    user_ip_address=request.META.get('REMOTE_ADDR', '')
                )
            messages.success(request, 'Polling unit and party results saved successfully!')
        return redirect('add_polling_unit')

    return render(request, 'election/add_polling_unit.html', {
        'states': states,
        'parties': parties,
    })
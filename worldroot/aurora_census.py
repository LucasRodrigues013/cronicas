"""Read-only Aurora historical observations for the existing census report.

Called only after full simulation replay succeeds. Origin, accommodation,
capacity and attendance are independent dimensions, never additional residents.
This report does not create any new state or infer individual assignments.
"""
from . import world_simulation as w
from . import aurora_manifestation as manifest
from . import aurora_welcome as welcome
from . import aurora_residence as residence

def observations(entries,entity):
    if entity!="tres-arcos":
        return None
    found={}
    kinds={"genesis_manifestation":("origins",manifest.EPISODE),
           "aurora_shelter":("shelter",welcome.EPISODE),
           "aurora_housing":("housing",welcome.EPISODE),
           "aurora_assembly":("assembly",welcome.EPISODE),
           "aurora_residence_choices":("residence_choices",residence.EPISODE)}
    for entry in entries:
        target=entry["target"]
        for event in entry["events"]:
            kind=event.get("kind")
            if kind not in kinds:
                continue
            key,episode=kinds[kind]
            w.need(target["episode_id"]==episode and key not in found
                   and event.get("cohort")=="aurora-g2" and event.get("status")=="APPLIED"
                   and event.get("resident_delta")==0 and event.get("membership_delta")==0
                   and event.get("changes")==[],"Invalid or duplicated Aurora census observation")
            source=event.get("source",{})
            if key=="origins":
                w.need(event.get("person_origins")==manifest.TOTAL,"Invalid cohort origin count")
                value={"person_origins":event["person_origins"]}
            elif key=="residence_choices":
                w.need("assembly" in found and event.get("person_origins")==0 and event.get("occupancy") is None
                       and event.get("confirmed_choices")==286 and event.get("unnamed_choices")==284
                       and {n.get("person_id"):n.get("name") for n in event.get("named_choices",[])}==residence.NAMED
                       and len(event.get("named_choices",[]))==2,"Invalid residence subtotal")
                value={k:event[k] for k in ("confirmed_choices","named_choices","unnamed_choices","destination","occupancy")}
            else:
                w.need("origins" in found and event.get("person_origins")==0
                       and event.get("individual_assignments") is None
                       and set(event.get("quantities",{}))==welcome.FIELDS[key],
                       "Welcome observation cannot create persons or assign residence")
                value=event["quantities"]
            found[key]={"episode":episode,"sequence":target["sequence"],
                        "minute":event["minute"],"source":source,"values":value}
    if not found:
        return None
    return {"status":"VERIFIED_HISTORICAL_OBSERVATIONS_NOT_CURRENT_RESIDENT_CENSUS",
            "cohort":"aurora-g2","observations":found,
            "individual_permanent_residence":None,"individual_military_membership":None,
            "counted_as_population_delta":0,
            "note":"Origins, accommodation, additional housing capacity and assembly attendance describe different historical observations. Never sum them or add them to the baseline. Individual permanent residence and actual service membership require separate source-bound records."}

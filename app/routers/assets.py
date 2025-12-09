from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from app import models, schemas
from app.database import get_db
from app.auth import get_current_user
from datetime import datetime

router = APIRouter(prefix="/assets", tags=["assets"])


@router.post("/", response_model=schemas.Asset)
def create_asset(
    asset: schemas.AssetCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Create a new asset"""
    asset_data = asset.model_dump()
    asset_data["user_id"] = current_user.id
    db_asset = models.Asset(**asset_data)
    db.add(db_asset)
    db.commit()
    db.refresh(db_asset)
    
    # Create initial value history entry
    history = models.AssetValueHistory(
        asset_id=db_asset.id,
        value=db_asset.current_value,
        source="manual",
        recorded_at=datetime.utcnow()
    )
    db.add(history)
    db.commit()
    
    return db_asset


@router.get("/", response_model=List[schemas.Asset])
def list_assets(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """List all assets for the current user"""
    assets = db.query(models.Asset).filter(
        models.Asset.user_id == current_user.id
    ).offset(skip).limit(limit).all()
    return assets


@router.get("/{asset_id}", response_model=schemas.Asset)
def get_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get a specific asset"""
    asset = db.query(models.Asset).filter(
        models.Asset.id == asset_id,
        models.Asset.user_id == current_user.id
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.put("/{asset_id}", response_model=schemas.Asset)
def update_asset(
    asset_id: int,
    asset_update: schemas.AssetUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Update an asset"""
    db_asset = db.query(models.Asset).filter(
        models.Asset.id == asset_id,
        models.Asset.user_id == current_user.id
    ).first()
    if not db_asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    update_data = asset_update.model_dump(exclude_unset=True)
    
    # If value is being updated, record in history
    if "current_value" in update_data and update_data["current_value"] != db_asset.current_value:
        history = models.AssetValueHistory(
            asset_id=db_asset.id,
            value=update_data["current_value"],
            source="manual",
            recorded_at=datetime.utcnow()
        )
        db.add(history)
    
    for key, value in update_data.items():
        setattr(db_asset, key, value)
    
    db.commit()
    db.refresh(db_asset)
    return db_asset


@router.delete("/{asset_id}")
def delete_asset(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Delete an asset"""
    db_asset = db.query(models.Asset).filter(
        models.Asset.id == asset_id,
        models.Asset.user_id == current_user.id
    ).first()
    if not db_asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    db.delete(db_asset)
    db.commit()
    return {"message": "Asset deleted successfully"}


@router.get("/{asset_id}/history", response_model=List[schemas.AssetValueHistory])
def get_asset_history(
    asset_id: int,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Get value history for an asset"""
    asset = db.query(models.Asset).filter(
        models.Asset.id == asset_id,
        models.Asset.user_id == current_user.id
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    history = db.query(models.AssetValueHistory).filter(
        models.AssetValueHistory.asset_id == asset_id
    ).order_by(models.AssetValueHistory.recorded_at.desc()).limit(limit).all()
    
    return history


@router.post("/{asset_id}/refresh")
async def refresh_asset_value(
    asset_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Manually trigger value refresh from external sources"""
    from app.services.external_data import HomeHarvestService, KBBService, EbayService
    
    asset = db.query(models.Asset).filter(
        models.Asset.id == asset_id,
        models.Asset.user_id == current_user.id
    ).first()
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    
    new_value = None
    source = "manual"
    additional_data = {}
    
    try:
        # Use live_data_source if set, otherwise infer from asset type
        data_source = asset.live_data_source or "none"
        
        # Check if we have the required data for the source
        if data_source == "homeharvest" or (asset.asset_type == models.AssetType.HOUSE and asset.address and data_source == "none"):
            if not asset.address:
                raise HTTPException(status_code=400, detail="Address is required for HomeHarvest. Please add an address to this asset.")
            
            home_data = await HomeHarvestService.get_home_value(asset.address)
            if home_data and home_data.get('price'):
                new_value = home_data['price']
                source = "homeharvest"
                additional_data = home_data
        
        elif data_source == "kbb" or (asset.asset_type == models.AssetType.CAR and asset.year and asset.make and asset.model and data_source == "none"):
            if not (asset.year and asset.make and asset.model):
                raise HTTPException(status_code=400, detail="Year, make, and model are required for KBB. Please add these details to this asset.")
            
            car_data = await KBBService.get_car_value(
                asset.year, asset.make, asset.model, asset.mileage or 0
            )
            if car_data and car_data.get('value'):
                new_value = car_data['value']
                source = car_data.get('source', 'kbb')
                additional_data = car_data
        
        elif data_source == "ebay" or (asset.asset_type == models.AssetType.OTHER and asset.ebay_search_term and data_source == "none"):
            if not asset.ebay_search_term:
                raise HTTPException(status_code=400, detail="eBay search term is required. Please add a search term to this asset.")
            
            new_value = await EbayService.get_item_value(asset.ebay_search_term)
            source = "ebay"
        
        elif data_source == "none":
            raise HTTPException(status_code=400, detail="No live data source configured. Please select a data source or update the value manually.")
        
        if new_value and new_value > 0:
            asset.current_value = new_value
            asset.last_updated = datetime.utcnow()
            
            # Update live_data_source if it was inferred
            if not asset.live_data_source:
                asset.live_data_source = source
            
            history = models.AssetValueHistory(
                asset_id=asset.id,
                value=new_value,
                source=source,
                recorded_at=datetime.utcnow()
            )
            db.add(history)
            db.commit()
            db.refresh(asset)
            
            return {
                "message": f"Asset value updated to ${new_value:,.2f} from {source}",
                "asset": asset,
                "additional_data": additional_data
            }
        else:
            # Provide helpful error message based on data source
            error_messages = {
                "homeharvest": "HomeHarvest couldn't fetch the property from Realtor.com. This could be due to: 1) Realtor.com blocking requests (try again later), 2) Property not listed, or 3) Address format incorrect. Try manually updating the value.",
                "kbb": "KBB lookup failed. Using depreciation estimate instead. The value has been calculated based on the vehicle's age and mileage.",
                "ebay": "eBay market data unavailable. Try refining your search term or manually update the value."
            }
            
            detail = error_messages.get(data_source, "Could not fetch updated value. Check asset details and live data source.")
            raise HTTPException(status_code=400, detail=detail)
    
    except HTTPException:
        raise
    except Exception as e:
        error_msg = str(e)
        if "403" in error_msg or "Forbidden" in error_msg:
            raise HTTPException(
                status_code=503,
                detail="The data source is temporarily blocking requests. Please try again later or update the value manually."
            )
        raise HTTPException(status_code=500, detail=f"Error refreshing asset value: {error_msg}")


import pytest
from src.transformation.registry import TransformRegistry
from src.transformation.transforms.column_transforms import RenameColumnTransform

def test_registry_registration():
    registry = TransformRegistry.get_instance()
    assert "rename_column" in registry.names()
    
    transform_class = registry.get("rename_column")
    assert transform_class == RenameColumnTransform
    
    from src.common.exceptions import UnknownTransformError
    with pytest.raises(UnknownTransformError):
        TransformRegistry.get_instance().get("non_existent")
